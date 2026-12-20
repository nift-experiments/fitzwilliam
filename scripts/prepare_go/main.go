package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"flag"
	"fmt"
	"html"
	"os"
	"path/filepath"
	"regexp"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
)

var tagRe = regexp.MustCompile(`(?i)</?(?:p|br|div|span|a|b|i|em|strong|ul|ol|li|h[1-6]|img|sub|sup|table|tr|td|th|blockquote|small|big|font|hr|style|script)(?:\s[^>]*)?/?>`)
var ridRe = regexp.MustCompile(`/(?:agent|exhibition|publication|media|term|object|terminology)/([^/?#]+)`)

const notice = "Unofficial Nift Labs migration experiment. Not affiliated with or endorsed by the Fitzwilliam Museum. Source metadata: Fitzwilliam Museum public collection dataset (CC0); no artwork or photograph images are redistributed."
const agentNotice = "Unofficial Nift Labs migration experiment. Not affiliated with or endorsed by the Fitzwilliam Museum. Metadata: Fitzwilliam Museum public dataset (CC0); no image binaries redistributed."
const familiesOrder = "objects,agents,exhibitions,publications,terminology,images,iiif"

var families = []string{"objects", "agents", "exhibitions", "publications", "terminology", "images", "iiif"}
var familyDir = map[string]string{"objects": "id/object", "agents": "id/agent", "exhibitions": "id/exhibition", "publications": "id/publication", "terminology": "id/terminology", "images": "id/image", "iiif": "id/image/iiif"}

type Options struct {
	root, mode, rawRoot, optionalContent  bool
	workers, limitPerFamily, limitObjects int
}

func cleanAny(v any) string { return clean(v) }
func clean(v any) string {
	switch x := v.(type) {
	case nil:
		return ""
	case string:
		s := x
		if strings.ContainsAny(s, "<&") {
			s = tagRe.ReplaceAllString(s, " ")
			s = html.UnescapeString(s)
		}
		if s == "" {
			return ""
		}
		// Fast path: ordinary single-space internal text.
		if !strings.ContainsAny(s, "\n\r\t") && !strings.Contains(s, "  ") && strings.TrimSpace(s) == s {
			return s
		}
		return strings.Join(strings.Fields(s), " ")
	case []any:
		parts := make([]string, 0, len(x))
		for _, y := range x {
			if z := clean(y); z != "" {
				parts = append(parts, z)
			}
		}
		return strings.Join(parts, "; ")
	case map[string]any:
		for _, k := range []string{"value", "summary_title", "name", "title", "text", "location"} {
			if val, ok := x[k]; ok {
				return clean(val)
			}
		}
		return ""
	case bool:
		if x {
			return "True"
		}
		return "False"
	case json.Number:
		return string(x)
	case float64:
		return strconv.FormatFloat(x, 'f', -1, 64)
	default:
		return strings.Join(strings.Fields(fmt.Sprint(x)), " ")
	}
}
func first(v any) any {
	if a, ok := v.([]any); ok {
		if len(a) == 0 {
			return nil
		}
		return a[0]
	}
	return v
}
func vals(v any) []any {
	if v == nil {
		return nil
	}
	if a, ok := v.([]any); ok {
		return a
	}
	return []any{v}
}
func dget(v any) map[string]any {
	if m, ok := v.(map[string]any); ok {
		return m
	}
	return nil
}
func mget(m map[string]any, key string) any {
	if m == nil {
		return nil
	}
	return m[key]
}
func dgetk(v any, key string) any { return mget(dget(v), key) }
func dgetmap(v any, key string) any {
	m := dget(v)
	if m == nil {
		return map[string]any{}
	}
	out := m[key]
	if _, ok := out.(map[string]any); ok {
		return out
	}
	return map[string]any{}
}
func dgetmapk(v any, key, sub string) any {
	first := dget(v)
	if first == nil {
		return map[string]any{}
	}
	return dgetmap(first[key], sub)
}
func findValues(obj any, keys map[string]bool) []any {
	out := make([]any, 0, 2)
	var walk func(any)
	walk = func(x any) {
		switch y := x.(type) {
		case map[string]any:
			for k, v := range y {
				if keys[k] && v != nil {
					if _, isList := v.([]any); !isList || len(v.([]any)) > 0 {
						if _, isMap := v.(map[string]any); !isMap || len(v.(map[string]any)) > 0 {
							out = append(out, v)
						}
					}
				}
				walk(v)
			}
		case []any:
			for _, v := range y {
				walk(v)
			}
		}
	}
	walk(obj)
	return out
}
func deepRefs(obj any, kind string) []map[string]any {
	out := make([]map[string]any, 0, 4)
	seen := map[string]bool{}
	markers := []string{"/" + kind + "/", "/id/" + kind + "/", "/" + kind + "s/", "/api/v1/" + kind + "s/", "/terminology/" + kind + "-"}
	var walk func(any)
	walk = func(x any) {
		switch y := x.(type) {
		case map[string]any:
			uris := make([]string, 0, 4)
			for _, k := range []string{"apiURI", "URI", "uri"} {
				for _, v := range vals(y[k]) {
					uris = append(uris, clean(v))
				}
			}
			if loc, ok := y["location"]; ok {
				uris = append(uris, clean(loc))
			}
			match := false
			for _, u := range uris {
				for _, m := range markers {
					if strings.Contains(u, m) {
						match = true
						break
					}
				}
				if match {
					break
				}
			}
			if match {
				rid := ""
				for _, k := range []string{"id", "term", "agent", "exhibition", "publication", "media", "object"} {
					if v, ok := y[k]; ok && v != nil {
						rid = clean(first(v))
						if rid != "" {
							break
						}
					}
				}
				if rid == "" {
					for _, u := range uris {
						if m := ridRe.FindStringSubmatch(u); len(m) > 1 {
							rid = m[1]
							break
						}
					}
				}
				title := clean(y["summary_title"])
				if title == "" {
					title = clean(y["name"])
				}
				if title == "" {
					title = clean(y["title"])
				}
				key := rid + "\x1f" + title
				if rid != "" && !seen[key] {
					seen[key] = true
					role := ""
					if y["role"] != nil {
						role = clean(first(y["role"]))
					}
					if title == "" {
						title = rid
					}
					out = append(out, map[string]any{"id": rid, "title": title, "role": role})
				}
			}
			for _, v := range y {
				walk(v)
			}
		case []any:
			for _, v := range y {
				walk(v)
			}
		}
	}
	walk(obj)
	return out
}
func asMap(v any) map[string]any { m, _ := v.(map[string]any); return m }
func asList(v any) []any         { a, _ := v.([]any); return a }

func objectContext(d map[string]any, pri string) (map[string]any, any) {
	title := ""
	tvals := findValues(d, map[string]bool{"title": true})
	if len(tvals) > 0 {
		title = clean(first(tvals))
	}
	if title == "" {
		title = clean(d["summary_title"])
	}
	if title == "" {
		title = "Object " + pri
	}
	if ts := asList(d["title"]); len(ts) > 0 {
		if td := asMap(ts[0]); td != nil {
			if v, ok := td["value"]; ok {
				if _, isS := v.(string); isS {
					title = clean(v)
				}
				if _, isL := v.([]any); isL {
					title = clean(v)
				}
			}
		}
	}
	access := ""
	for _, ident := range vals(d["identifier"]) {
		if im := asMap(ident); im != nil {
			if im["accession_number"] != nil {
				access = clean(first(im["accession_number"]))
				break
			}
			if im["priref"] != nil {
				continue
			}
			if strings.Contains(strings.ToLower(clean(im["type"])), "accession") {
				access = clean(im["value"])
				break
			}
		}
	}
	dept := clean(d["department"])
	otype := ""
	var sn []any
	if d["summary"] != nil {
		sn = vals(d["summary"])
	} else {
		sn = vals(d["name"])
	}
	for _, x := range sn {
		if xm := asMap(x); xm != nil && xm["summary_title"] != nil {
			otype = clean(first(xm["summary_title"]))
			break
		}
	}
	creation := dgetk(dgetk(dgetk(d, "lifecycle"), "creation"), "maker")
	makersAny := make([]any, 0)
	for _, m := range deepRefs(creation, "agent") {
		id := m["id"].(string)
		role := m["role"].(string)
		if strings.HasPrefix(id, "agent-") || strings.Contains(role, "maker") {
			makersAny = append(makersAny, m)
		}
	}
	if len(makersAny) == 0 {
		for _, m := range deepRefs(creation, "terminology") {
			makersAny = append(makersAny, m)
		}
	}
	makerTitles := make([]string, 0, len(makersAny))
	for _, m := range makersAny {
		t := m.(map[string]any)["title"].(string)
		if t != "" {
			makerTitles = append(makerTitles, t)
		}
	}
	makerDisplay := strings.Join(makerTitles, ", ")
	if len(makerDisplay) > 500 {
		makerDisplay = makerDisplay[:500]
	}
	date := ""
	for _, x := range vals(dgetk(dgetk(dgetk(d, "lifecycle"), "creation"), "date")) {
		if xm := asMap(x); xm != nil {
			date = clean(xm["value"])
			if date == "" {
				date = clean(xm["earliest"])
			}
			if date == "" {
				date = clean(xm["latest"])
			}
			if date != "" {
				break
			}
		}
	}
	descriptions := make([]any, 0)
	for _, x := range vals(d["description"]) {
		var v any = x
		if xm := asMap(x); xm != nil {
			v = xm["value"]
		}
		if s := clean(v); s != "" {
			descriptions = append(descriptions, s)
		}
	}
	notes := make([]any, 0)
	for _, x := range vals(d["note"]) {
		if xm := asMap(x); xm != nil {
			notes = append(notes, clean(xm["type"])+": "+clean(xm["value"]))
		}
	}
	materials := make([]any, 0)
	techniques := make([]any, 0)
	measurements := make([]any, 0)
	components := make([]any, 0)
	for _, comp := range vals(d["component"]) {
		cm := asMap(comp)
		if cm == nil {
			continue
		}
		name := clean(cm["name"])
		mats := make([]any, 0)
		for _, m := range vals(cm["materials"]) {
			if mm := asMap(m); mm != nil {
				if s := clean(first(mm["summary_title"])); s != "" {
					mats = append(mats, s)
					materials = append(materials, s)
				}
			}
		}
		if name != "" || len(mats) > 0 {
			components = append(components, map[string]any{"name": name, "materials": mats})
		}
	}
	for _, x := range vals(d["techniques"]) {
		if xm := asMap(x); xm != nil && xm["summary_title"] != nil {
			techniques = append(techniques, clean(first(xm["summary_title"])))
		}
	}
	appendDim := func(dim any) {
		if dm := asMap(dim); dm != nil {
			measurements = append(measurements, map[string]any{"type": clean(dm["dimension"]), "value": clean(dm["value"]), "units": clean(dm["units"])})
		}
	}
	if mr := asMap(d["measurements"]); mr != nil {
		for _, dim := range vals(mr["dimensions"]) {
			appendDim(dim)
		}
	} else {
		for _, x := range vals(d["measurements"]) {
			if xm := asMap(x); xm != nil {
				if xm["dimensions"] != nil {
					for _, dim := range vals(xm["dimensions"]) {
						appendDim(dim)
					}
				} else {
					measurements = append(measurements, map[string]any{"type": clean(xm["type"]), "value": clean(xm["value"]), "units": clean(xm["units"])})
				}
			}
		}
	}
	mm := vals(d["multimedia"])
	imageSummary := make([]any, 0)
	lim := len(mm)
	if lim > 8 {
		lim = 8
	}
	for _, m := range mm[:lim] {
		if mmm := asMap(m); mmm != nil {
			orig := mmm["original"]
			if orig == nil {
				orig = mmm["large"]
			}
			if orig == nil {
				orig = mmm["preview"]
			}
			if orig == nil {
				orig = map[string]any{}
			}
			om := asMap(orig)
			dims := map[string]string{}
			for _, dd := range vals(dgetk(dgetk(om, "measurements"), "dimensions")) {
				if ddm := asMap(dd); ddm != nil {
					dims[clean(ddm["dimension"])] = clean(ddm["value"])
				}
			}
			imageSummary = append(imageSummary, map[string]any{"format": clean(first(om["format"])), "width": dims["width"], "height": dims["height"], "has_preview": mmm["preview"] != nil})
		}
	}
	metaDesc := "Fitzwilliam Museum object " + access + ": " + title
	if access == "" {
		metaDesc = "Fitzwilliam Museum object " + pri + ": " + title
	}
	if len(descriptions) > 0 {
		s := descriptions[0].(string)
		if len(s) > 240 {
			s = s[:240]
		}
		metaDesc = s
	}
	ctx := map[string]any{"family": "object", "source_id": "object-" + pri, "id": pri, "url": "/id/object/" + pri, "title": title, "meta_title": title, "meta_description": metaDesc, "accession_number": access, "department": dept, "object_type": otype, "makers": makersAny, "maker_display": makerDisplay, "date": date, "materials": materials, "techniques": techniques, "components": components, "measurements": measurements, "description": descriptions, "notes": notes, "images": imageSummary, "image_count": len(mm), "source_uri": clean(first(d["URI"])), "notice": notice, "license": "Metadata CC0; image binaries not redistributed; rights per source record."}
	if ctx["source_uri"] == "" {
		ctx["source_uri"] = "https://data.fitzmuseum.cam.ac.uk/id/object/" + pri
	}
	search := map[string]any{"id": pri, "title": title, "accession": access, "department": dept, "url": "/id/object/" + pri, "family": "object"}
	return ctx, search
}
func firstNonEmpty(vals ...any) string {
	for _, v := range vals {
		if s := clean(v); s != "" {
			return s
		}
	}
	return ""
}
func agentCtx(d map[string]any, id string) (map[string]any, any) {
	title := firstNonEmpty(d["summary_title"], first(findValues(d, map[string]bool{"name": true})), d["name"])
	if title == "" {
		title = id
	}
	names := make([]any, 0)
	for _, x := range vals(d["name"]) {
		if xm := asMap(x); xm != nil && xm["value"] != nil {
			names = append(names, clean(xm["value"]))
		}
	}
	var dv any = d["description"]
	if dv == nil {
		dv = d["biography"]
	}
	desc := make([]any, 0)
	for _, x := range vals(dv) {
		var v any = x
		if xm := asMap(x); xm != nil {
			v = xm["value"]
		}
		if s := clean(v); s != "" {
			desc = append(desc, s)
		}
	}
	meta := "Fitzwilliam Museum agent record: " + title
	if len(desc) > 0 {
		s := desc[0].(string)
		if len(s) > 240 {
			s = s[:240]
		}
		meta = s
	}
	ctx := map[string]any{"family": "agent", "source_id": id, "id": id, "url": "/id/agent/" + id, "title": title, "meta_title": title, "meta_description": meta, "names": names, "description": desc, "source_uri": clean(first(d["URI"])), "notice": notice, "license": "Metadata CC0."}
	if ctx["source_uri"] == "" {
		ctx["source_uri"] = "https://data.fitzmuseum.cam.ac.uk/id/agent/" + id
	}
	return ctx, map[string]any{"id": id, "title": title, "url": "/id/agent/" + id, "family": "agent"}
}
func exhibitionCtx(d map[string]any, id string) (map[string]any, any) {
	title := firstNonEmpty(d["summary_title"], first(findValues(d, map[string]bool{"title": true})))
	if title == "" {
		title = id
	}
	venues := make([]any, 0)
	for _, v := range vals(d["venues"]) {
		if vm := asMap(v); vm != nil {
			dates := make([]any, 0)
			for _, dd := range vals(dgetk(dgetk(vm, "dates"), "date")) {
				if ddm := asMap(dd); ddm != nil {
					fm := asMap(ddm["from"])
					s := clean(first(fm["value"]))
					if s == "" {
						s = clean(ddm["earliest"])
					}
					if s == "" {
						s = clean(ddm["value"])
					}
					if s != "" {
						dates = append(dates, s)
					}
				}
			}
			venues = append(venues, map[string]any{"name": clean(vm["summary_title"]), "dates": dates})
		}
	}
	desc := make([]any, 0)
	for _, x := range vals(d["description"]) {
		var v any = x
		if xm := asMap(x); xm != nil {
			v = xm["value"]
		}
		if s := clean(v); s != "" {
			desc = append(desc, s)
		}
	}
	meta := "Fitzwilliam Museum exhibition: " + title
	if len(desc) > 0 {
		s := desc[0].(string)
		if len(s) > 240 {
			s = s[:240]
		}
		meta = s
	}
	ctx := map[string]any{"family": "exhibition", "source_id": id, "id": id, "url": "/id/exhibition/" + id, "title": title, "meta_title": title, "meta_description": meta, "venues": venues, "description": desc, "source_uri": clean(first(d["URI"])), "notice": notice, "license": "Metadata CC0."}
	if ctx["source_uri"] == "" {
		ctx["source_uri"] = "https://data.fitzmuseum.cam.ac.uk/id/exhibition/" + id
	}
	return ctx, map[string]any{"id": id, "title": title, "url": "/id/exhibition/" + id, "family": "exhibition"}
}
func publicationCtx(d map[string]any, id string) (map[string]any, any) {
	title := firstNonEmpty(d["summary_title"], first(findValues(d, map[string]bool{"title": true})))
	if title == "" {
		title = id
	}
	dates := make([]any, 0)
	places := make([]any, 0)
	for _, p := range vals(dgetk(dgetk(d, "lifecycle"), "publication")) {
		if pm := asMap(p); pm != nil {
			for _, dd := range vals(pm["date"]) {
				if ddm := asMap(dd); ddm != nil {
					s := clean(ddm["value"])
					if s == "" {
						s = clean(ddm["earliest"])
					}
					if s == "" {
						s = clean(ddm["latest"])
					}
					dates = append(dates, s)
				}
			}
			for _, pl := range vals(pm["place"]) {
				if plm := asMap(pl); plm != nil {
					s := clean(plm["summary_title"])
					if s == "" {
						s = clean(plm["name"])
					}
					places = append(places, s)
				}
			}
		}
	}
	desc := make([]any, 0)
	for _, x := range vals(d["description"]) {
		var v any = x
		if xm := asMap(x); xm != nil {
			v = xm["value"]
		}
		if s := clean(v); s != "" {
			desc = append(desc, s)
		}
	}
	meta := "Fitzwilliam Museum publication: " + title
	if len(desc) > 0 {
		s := desc[0].(string)
		if len(s) > 240 {
			s = s[:240]
		}
		meta = s
	}
	ctx := map[string]any{"family": "publication", "source_id": id, "id": id, "url": "/id/publication/" + id, "title": title, "meta_title": title, "meta_description": meta, "dates": dates, "places": places, "description": desc, "source_uri": clean(first(d["URI"])), "notice": notice, "license": "Metadata CC0."}
	if ctx["source_uri"] == "" {
		ctx["source_uri"] = "https://data.fitzmuseum.cam.ac.uk/id/publication/" + id
	}
	return ctx, map[string]any{"id": id, "title": title, "url": "/id/publication/" + id, "family": "publication"}
}
func terminologyCtx(d map[string]any, id string) (map[string]any, any) {
	title := firstNonEmpty(d["summary_title"], first(findValues(d, map[string]bool{"name": true})))
	if title == "" {
		title = id
	}
	var dv any = d["description"]
	if dv == nil {
		dv = d["note"]
	}
	desc := make([]any, 0)
	for _, x := range vals(dv) {
		var v any = x
		if xm := asMap(x); xm != nil {
			v = xm["value"]
		}
		if s := clean(v); s != "" {
			desc = append(desc, s)
		}
	}
	related := make([]any, 0)
	for _, k := range []string{"parent", "equivalent", "related"} {
		for _, x := range vals(d[k]) {
			if xm := asMap(x); xm != nil {
				rid := ""
				if am := asMap(xm["admin"]); am != nil {
					rid = clean(first(am["id"]))
				}
				tt := clean(xm["summary_title"])
				if tt == "" {
					tt = clean(xm["name"])
				}
				if tt != "" {
					related = append(related, map[string]any{"id": rid, "title": tt})
				}
			}
		}
	}
	meta := "Fitzwilliam Museum terminology record: " + title
	if len(desc) > 0 {
		s := desc[0].(string)
		if len(s) > 240 {
			s = s[:240]
		}
		meta = s
	}
	ctx := map[string]any{"family": "terminology", "source_id": id, "id": id, "url": "/id/terminology/" + id, "title": title, "meta_title": title, "meta_description": meta, "description": desc, "related": related, "source_uri": clean(first(d["URI"])), "notice": notice, "license": "Metadata CC0."}
	if ctx["source_uri"] == "" {
		ctx["source_uri"] = "https://data.fitzmuseum.cam.ac.uk/id/terminology/" + id
	}
	return ctx, map[string]any{"id": id, "title": title, "url": "/id/terminology/" + id, "family": "terminology"}
}
func imageCtx(d map[string]any, id string) (map[string]any, any) {
	obj := asMap(d["objects"])
	title := ""
	objID := ""
	if obj != nil {
		title = clean(obj["summary_title"])
		objID = clean(first(obj["id"]))
	}
	if title == "" {
		title = clean(first(findValues(d, map[string]bool{"summary_title": true})))
	}
	if title == "" {
		title = id
	}
	imgs := asMap(d["images"])
	meta := map[string]any{}
	for _, k := range []string{"preview", "original", "large"} {
		if vm := asMap(imgs[k]); vm != nil {
			dims := map[string]string{}
			for _, dd := range vals(dgetk(dgetk(vm, "measurements"), "dimensions")) {
				if ddm := asMap(dd); ddm != nil {
					dims[clean(ddm["dimension"])] = clean(ddm["value"])
				}
			}
			meta[k] = map[string]any{"format": clean(first(vm["format"])), "width": dims["width"], "height": dims["height"]}
		}
	}
	ctx := map[string]any{"family": "image", "source_id": id, "id": id, "url": "/id/image/" + id, "title": title, "meta_title": title, "meta_description": "Fitzwilliam Museum image metadata record " + id + " for " + title + ". Image binary is not redistributed.", "object_id": objID, "images_metadata": meta, "source_uri": clean(first(d["uri"])), "notice": notice, "license": "Image metadata CC0; image binaries are not redistributed and remote images are not requested."}
	if ctx["source_uri"] == "" {
		ctx["source_uri"] = "https://data.fitzmuseum.cam.ac.uk/id/image/" + id
	}
	return ctx, map[string]any{"id": id, "title": title, "url": "/id/image/" + id, "family": "image"}
}
func iiifCtx(d map[string]any, id string) (map[string]any, any) {
	obj := asMap(d["objects"])
	title := ""
	objID := ""
	if obj != nil {
		title = clean(obj["summary_title"])
		objID = clean(first(obj["id"]))
	}
	if title == "" {
		title = clean(first(findValues(d, map[string]bool{"summary_title": true})))
	}
	if title == "" {
		title = id
	}
	ctx := map[string]any{"family": "iiif", "source_id": id, "id": id, "url": "/id/image/iiif/" + id, "title": title, "meta_title": title, "meta_description": "Fitzwilliam Museum IIIF metadata record " + id + " for " + title + ". No image binary or remote viewer is embedded.", "object_id": objID, "manifest_uri": clean(first(d["manifestURI"])), "metadata_uri": clean(first(d["iiifMetadata"])), "source_uri": clean(first(d["apiURI"])), "notice": notice, "license": "IIIF metadata CC0; image binaries not redistributed; manifest links are informational only."}
	if ctx["source_uri"] == "" {
		ctx["source_uri"] = "https://data.fitzmuseum.cam.ac.uk/id/image/iiif/" + id
	}
	return ctx, map[string]any{"id": id, "title": title, "url": "/id/image/iiif/" + id, "family": "iiif"}
}

// Agent compact context builders
func agentObject(d map[string]any, pri string) (map[string]any, any) {
	fctx, _ := objectContext(d, pri)
	ctx := map[string]any{"f": "object", "i": pri, "t": fctx["title"], "u": "/id/object/" + pri, "m": fctx["meta_description"], "desc": fctx["description"], "notes": fctx["notes"]}
	x := make([]any, 0)
	add := func(k, v string) {
		if v != "" {
			x = append(x, []any{k, v})
		}
	}
	add("Accession number", clean(fctx["accession_number"]))
	add("Object type", clean(fctx["object_type"]))
	add("Department", clean(fctx["department"]))
	add("Date", clean(fctx["date"]))
	add("Makers", clean(fctx["maker_display"]))
	mats := make([]string, 0)
	for _, m := range vals(fctx["materials"]) {
		mats = append(mats, clean(m))
	}
	add("Materials", strings.Join(mats, ", "))
	tech := make([]string, 0)
	for _, m := range vals(fctx["techniques"]) {
		tech = append(tech, clean(m))
	}
	add("Techniques", strings.Join(tech, ", "))
	comps := make([]string, 0)
	for _, c := range vals(fctx["components"]) {
		cm := asMap(c)
		ms := make([]string, 0)
		for _, m := range vals(cm["materials"]) {
			ms = append(ms, clean(m))
		}
		comps = append(comps, clean(cm["name"])+": "+strings.Join(ms, ", "))
	}
	add("Components", strings.Join(comps, "; "))
	meas := make([]string, 0)
	for _, m := range vals(fctx["measurements"]) {
		mm := asMap(m)
		meas = append(meas, clean(mm["type"])+": "+clean(mm["value"])+" "+clean(mm["units"]))
	}
	add("Measurements", strings.Join(meas, "; "))
	add("Image assets referenced", strconv.Itoa(len(vals(d["multimedia"]))))
	add("Source record", clean(first(d["URI"])))
	ctx["x"] = x
	ctx["notice"] = agentNotice
	ctx["lic"] = "Metadata CC0; image binaries not redistributed."
	return ctx, []any{clean(fctx["title"]), "/id/object/" + pri, pri, clean(fctx["accession_number"]), clean(fctx["department"])}
}
func agentAgent(d map[string]any, id string) (map[string]any, any) {
	fctx, _ := agentCtx(d, id)
	names := make([]string, 0)
	for _, n := range vals(fctx["names"]) {
		names = append(names, clean(n))
	}
	x := make([]any, 0)
	add := func(k, v string) {
		if v != "" {
			x = append(x, []any{k, v})
		}
	}
	add("Names", strings.Join(names, "; "))
	add("Identifier", id)
	add("Source record", clean(first(d["URI"])))
	ctx := map[string]any{"f": "agent", "i": id, "t": fctx["title"], "u": "/id/agent/" + id, "m": fctx["meta_description"], "desc": fctx["description"], "notes": []any{}, "x": x, "notice": agentNotice, "lic": "Metadata CC0."}
	return ctx, []any{clean(fctx["title"]), "/id/agent/" + id, id, "", ""}
}
func agentExhibition(d map[string]any, id string) (map[string]any, any) {
	fctx, _ := exhibitionCtx(d, id)
	venues := make([]string, 0)
	for _, v := range vals(fctx["venues"]) {
		vm := asMap(v)
		s := clean(vm["name"])
		ds := make([]string, 0)
		for _, dd := range vals(vm["dates"]) {
			ds = append(ds, clean(dd))
		}
		if len(ds) > 0 {
			s += " (" + strings.Join(ds, ", ") + ")"
		}
		venues = append(venues, s)
	}
	x := make([]any, 0)
	add := func(k, v string) {
		if v != "" {
			x = append(x, []any{k, v})
		}
	}
	add("Venues", strings.Join(venues, "; "))
	add("Identifier", id)
	add("Source record", clean(first(d["URI"])))
	ctx := map[string]any{"f": "exhibition", "i": id, "t": fctx["title"], "u": "/id/exhibition/" + id, "m": fctx["meta_description"], "desc": fctx["description"], "notes": []any{}, "x": x, "notice": agentNotice, "lic": "Metadata CC0."}
	return ctx, []any{clean(fctx["title"]), "/id/exhibition/" + id, id, "", ""}
}
func agentPublication(d map[string]any, id string) (map[string]any, any) {
	fctx, _ := publicationCtx(d, id)
	dates := make([]string, 0)
	for _, s := range vals(fctx["dates"]) {
		if clean(s) != "" {
			dates = append(dates, clean(s))
		}
	}
	places := make([]string, 0)
	for _, s := range vals(fctx["places"]) {
		if clean(s) != "" {
			places = append(places, clean(s))
		}
	}
	x := make([]any, 0)
	add := func(k, v string) {
		if v != "" {
			x = append(x, []any{k, v})
		}
	}
	add("Dates", strings.Join(dates, ", "))
	add("Places", strings.Join(places, ", "))
	add("Identifier", id)
	add("Source record", clean(first(d["URI"])))
	ctx := map[string]any{"f": "publication", "i": id, "t": fctx["title"], "u": "/id/publication/" + id, "m": fctx["meta_description"], "desc": fctx["description"], "notes": []any{}, "x": x, "notice": agentNotice, "lic": "Metadata CC0."}
	return ctx, []any{clean(fctx["title"]), "/id/publication/" + id, id, "", ""}
}
func agentTerminology(d map[string]any, id string) (map[string]any, any) {
	fctx, _ := terminologyCtx(d, id)
	rel := make([]string, 0)
	for _, r := range vals(fctx["related"]) {
		rel = append(rel, clean(asMap(r)["title"]))
	}
	x := make([]any, 0)
	add := func(k, v string) {
		if v != "" {
			x = append(x, []any{k, v})
		}
	}
	add("Related terms", strings.Join(rel, "; "))
	add("Identifier", id)
	add("Source record", clean(first(d["URI"])))
	ctx := map[string]any{"f": "terminology", "i": id, "t": fctx["title"], "u": "/id/terminology/" + id, "m": fctx["meta_description"], "desc": fctx["description"], "notes": []any{}, "x": x, "notice": agentNotice, "lic": "Metadata CC0."}
	return ctx, []any{clean(fctx["title"]), "/id/terminology/" + id, id, "", ""}
}
func agentImage(d map[string]any, id string) (map[string]any, any) {
	fctx, _ := imageCtx(d, id)
	imgs := asMap(fctx["images_metadata"])
	meta := make([]string, 0)
	for _, k := range []string{"preview", "original", "large"} {
		if m := asMap(imgs[k]); m != nil {
			meta = append(meta, k+": "+clean(m["format"])+" "+clean(m["width"])+"x"+clean(m["height"]))
		}
	}
	x := make([]any, 0)
	add := func(k, v string) {
		if v != "" {
			x = append(x, []any{k, v})
		}
	}
	add("Related object identifier", clean(fctx["object_id"]))
	add("Image metadata", strings.Join(meta, "; "))
	add("Source record", clean(first(d["uri"])))
	ctx := map[string]any{"f": "image", "i": id, "t": fctx["title"], "u": "/id/image/" + id, "m": "Fitzwilliam Museum image metadata record " + id + " for " + clean(fctx["title"]) + ". Image binary not redistributed.", "desc": []any{}, "notes": []any{}, "x": x, "notice": agentNotice, "lic": "Image metadata CC0; image binaries are not redistributed; remote images are not requested."}
	return ctx, []any{clean(fctx["title"]), "/id/image/" + id, id, "", ""}
}
func agentIIIF(d map[string]any, id string) (map[string]any, any) {
	fctx, _ := iiifCtx(d, id)
	x := make([]any, 0)
	add := func(k, v string) {
		if v != "" {
			x = append(x, []any{k, v})
		}
	}
	add("Related object identifier", clean(fctx["object_id"]))
	add("Manifest reference", clean(fctx["manifest_uri"]))
	add("Metadata reference", clean(fctx["metadata_uri"]))
	add("Source record", clean(first(d["apiURI"])))
	ctx := map[string]any{"f": "iiif", "i": id, "t": fctx["title"], "u": "/id/image/iiif/" + id, "m": "Fitzwilliam Museum IIIF metadata record " + id + " for " + clean(fctx["title"]) + ". No image binary or remote viewer embedded.", "desc": []any{}, "notes": []any{}, "x": x, "notice": agentNotice, "lic": "IIIF metadata CC0; image binaries not redistributed; manifest links informational only."}
	return ctx, []any{clean(fctx["title"]), "/id/image/iiif/" + id, id, "", ""}
}
func encodeJSON(v any) []byte {
	var b bytes.Buffer
	e := json.NewEncoder(&b)
	e.SetEscapeHTML(false)
	_ = e.Encode(v)
	return bytes.TrimRight(b.Bytes(), "\n")
}
func writeJSON(path string, v any) error { return os.WriteFile(path, encodeJSON(v), 0644) }
func loadRaw(path string) (map[string]any, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	var wrapped map[string]any
	dec := json.NewDecoder(bytes.NewReader(data))
	dec.UseNumber()
	if err := dec.Decode(&wrapped); err != nil {
		return nil, err
	}
	d, _ := wrapped["data"].(map[string]any)
	if d == nil {
		d = map[string]any{}
	}
	return d, nil
}

type taskResult struct {
	fam                     string
	count                   int
	routes, tracked, search string
	depts                   map[string]int
}
type chunkTask struct {
	fam         string
	files       []string
	mode        string
	ctxRoot     string
	contentRoot string
	optional    bool
}
type prepConfig struct {
	optional bool
	threads  int
}
type PrepMeta struct {
	Families    map[string]int `json:"families"`
	TotalRoutes int            `json:"total_routes"`
	Departments []string       `json:"departments"`
}

func processChunk(t chunkTask) taskResult {
	res := taskResult{fam: t.fam, depts: map[string]int{}}
	var routes, tracked, search strings.Builder
	writeCtx := func(name, fam string, ctx map[string]any, title string, srch any, tpl string) {
		outpath := filepath.Join(t.ctxRoot, name+".json")
		_ = os.MkdirAll(filepath.Dir(outpath), 0755)
		_ = writeJSON(outpath, ctx)
		if !t.optional {
			cpath := filepath.Join(t.contentRoot, name+".html")
			_ = os.MkdirAll(filepath.Dir(cpath), 0755)
			_ = os.WriteFile(cpath, nil, 0644)
		}
		if t.mode == "faithful" {
			routes.Write(encodeJSON(map[string]any{"name": name, "url": ctx["url"], "family": fam, "template": tpl, "source_id": ctx["source_id"]}))
			routes.WriteByte('\n')
			tracked.Write(encodeJSON(map[string]any{"name": name, "title": title, "template": tpl}))
			tracked.WriteByte('\n')
		} else {
			routes.Write(encodeJSON(map[string]any{"name": name, "url": ctx["u"], "family": fam, "template": tpl, "source_id": ctx["i"]}))
			routes.WriteByte('\n')
			tracked.Write(encodeJSON(map[string]any{"name": name, "title": title, "template": tpl}))
			tracked.WriteByte('\n')
		}
		if srch != nil {
			search.Write(encodeJSON(srch))
			search.WriteByte('\n')
		}
	}
	templates := map[string]string{"objects": "templates/object.html", "agents": "templates/agent.html", "exhibitions": "templates/exhibition.html", "publications": "templates/publication.html", "terminology": "templates/terminology.html", "images": "templates/image.html", "iiif": "templates/iiif.html"}
	for _, path := range t.files {
		d, err := loadRaw(path)
		if err != nil {
			continue
		}
		stem := strings.TrimSuffix(filepath.Base(path), ".json")
		rid := stem
		if t.fam == "objects" {
			rid = strings.TrimPrefix(stem, "object-")
		}
		var ctx map[string]any
		var srch any
		name := familyDir[t.fam] + "/" + rid
		switch t.fam {
		case "objects":
			if t.mode == "faithful" {
				ctx, srch = objectContext(d, rid)
			} else {
				ctx, srch = agentObject(d, rid)
			}
			dept := ""
			if t.mode == "faithful" {
				dept = clean(ctx["department"])
			} else {
				for _, row := range vals(ctx["x"]) {
					rm := asMap(row)
					if len(rm) == 0 {
						if rr, ok := row.([]any); ok && len(rr) > 0 && clean(rr[0]) == "Department" {
							dept = clean(rr[1])
						}
					}
				}
			}
			if dept != "" {
				res.depts[dept]++
			}
		case "agents":
			if t.mode == "faithful" {
				ctx, srch = agentCtx(d, rid)
			} else {
				ctx, srch = agentAgent(d, rid)
			}
		case "exhibitions":
			if t.mode == "faithful" {
				ctx, srch = exhibitionCtx(d, rid)
			} else {
				ctx, srch = agentExhibition(d, rid)
			}
		case "publications":
			if t.mode == "faithful" {
				ctx, srch = publicationCtx(d, rid)
			} else {
				ctx, srch = agentPublication(d, rid)
			}
		case "terminology":
			if t.mode == "faithful" {
				ctx, srch = terminologyCtx(d, rid)
			} else {
				ctx, srch = agentTerminology(d, rid)
			}
		case "images":
			if t.mode == "faithful" {
				ctx, _ = imageCtx(d, rid)
				srch = nil
			} else {
				ctx, _ = agentImage(d, rid)
				srch = nil
			}
		case "iiif":
			if t.mode == "faithful" {
				ctx, _ = iiifCtx(d, rid)
				srch = nil
			} else {
				ctx, _ = agentIIIF(d, rid)
				srch = nil
			}
		}
		ctx["name"] = name // used by caller? remove before write later
		delete(ctx, "name")
		name = familyDir[t.fam] + "/" + rid
		// Agent search record needs compact array, not dict
		if t.mode == "agent" && srch != nil {
			sm := srch.([]any)
			srch = []any{sm[0], sm[1], sm[2], sm[3], sm[4]}
		}
		title := ""
		if t.mode == "faithful" {
			title = clean(ctx["title"])
		} else {
			title = clean(ctx["t"])
		}
		tpl := "templates/page.html"
		if t.mode == "faithful" {
			tpl = templates[t.fam]
		}
		writeCtx(name, t.fam, ctx, title, srch, tpl)
		res.count++
	}
	res.routes = routes.String()
	res.tracked = tracked.String()
	res.search = search.String()
	return res
}

func main() {
	rootFlag := flag.String("root", "", "project root")
	modeFlag := flag.String("mode", "faithful", "faithful or agent")
	force := flag.Bool("force", false, "clean generated outputs first")
	workersFlag := flag.Int("workers", 0, "worker goroutines")
	limitPer := flag.Int("limit-per-family", 0, "subset limit per family")
	limitObj := flag.Int("limit-objects", 0, "subset limit for objects")
	chunkSize := flag.Int("chunk-size", 2000, "files per task")
	var changed multiFlag
	flag.Var(&changed, "changed", "raw dataset file that changed/was added/was deleted (repeatable)")
	flag.Parse()
	root := *rootFlag
	if root == "" {
		root, _ = os.Getwd()
	}
	mode := *modeFlag
	if mode != "faithful" && mode != "agent" {
		fmt.Fprintln(os.Stderr, "mode must be faithful or agent")
		os.Exit(2)
	}
	rawBase := os.Getenv("FITZ_DATA_DIR")
	if rawBase == "" {
		rawBase = filepath.Join(root, ".data")
	}
	rawRoot := filepath.Join(rawBase, "raw-data", "json")
	dataDir := os.Getenv("FITZ_DATA_DIR")
	if dataDir == "" {
		dataDir = filepath.Join(root, ".data")
	}
	rawRoot = filepath.Join(dataDir, "raw-data", "json")
	if len(changed) > 0 {
		runIncremental(root, mode, []string(changed), *workersFlag, *force)
		return
	}
	t0 := time.Now()
	gen := filepath.Join(root, "generated")
	ctxRoot := filepath.Join(gen, "data", "routes")
	searchRoot := filepath.Join(gen, "search")
	content := filepath.Join(root, "content")
	trackedPath := filepath.Join(root, ".nift", "tracked.json")
	if *force {
		for _, p := range []string{gen, content} {
			_ = os.RemoveAll(p)
		}
	}
	for _, p := range []string{ctxRoot, searchRoot, content, filepath.Join(root, ".nift")} {
		_ = os.MkdirAll(p, 0755)
	}
	// read optional-content
	optional := false
	if b, err := os.ReadFile(filepath.Join(root, ".nift", "config.json")); err == nil {
		var m map[string]any
		if json.Unmarshal(b, &m) == nil {
			if cm := asMap(m["config"]); cm != nil {
				if v, ok := cm["optional-content"].(bool); ok {
					optional = v
				}
			}
		}
	}
	workers := *workersFlag
	if workers <= 0 {
		workers = runtime.NumCPU()
		if workers > 4 {
			workers = 4
		}
	}
	if workers < 1 {
		workers = 1
	}
	tasks := make([]chunkTask, 0)
	for _, fam := range families {
		dir := filepath.Join(rawRoot, fam+"-json")
		entries, err := os.ReadDir(dir)
		if err != nil {
			continue
		}
		names := make([]string, 0, len(entries))
		for _, e := range entries {
			if !e.IsDir() && strings.HasSuffix(e.Name(), ".json") {
				names = append(names, e.Name())
			}
		}
		sort.Strings(names)
		lim := *limitPer
		if fam == "objects" && *limitObj > 0 {
			lim = *limitObj
		}
		if lim > 0 && len(names) > lim {
			names = names[:lim]
		}
		_ = os.MkdirAll(filepath.Join(ctxRoot, familyDir[fam]), 0755)
		for i := 0; i < len(names); i += *chunkSize {
			end := i + *chunkSize
			if end > len(names) {
				end = len(names)
			}
			files := make([]string, end-i)
			for j, n := range names[i:end] {
				files[j] = filepath.Join(dir, n)
			}
			tasks = append(tasks, chunkTask{fam: fam, files: files, mode: mode, ctxRoot: ctxRoot, contentRoot: content, optional: optional})
		}
	}
	results := make([]taskResult, len(tasks))
	var wg sync.WaitGroup
	sem := make(chan struct{}, workers)
	var wmu sync.Mutex
	wg.Add(len(tasks))
	for i, task := range tasks {
		go func(i int, t chunkTask) {
			defer wg.Done()
			sem <- struct{}{}
			r := processChunk(t)
			wmu.Lock()
			results[i] = r
			wmu.Unlock()
			<-sem
		}(i, task)
	}
	wg.Wait()
	counts := map[string]int{}
	depts := map[string]int{}
	routesFile, _ := os.Create(filepath.Join(gen, "routes.jsonl"))
	trackedTmp := filepath.Join(root, ".nift", ".tracked.json.tmp")
	trackedFile, _ := os.Create(trackedTmp)
	_, _ = trackedFile.WriteString("{\"tracked\":[")
	searchFiles := map[string]*bufio.Writer{}
	for _, sf := range []string{"objects", "agents", "exhibitions", "publications", "terminology"} {
		if _, err := os.Stat(filepath.Join(rawRoot, sf+"-json")); err == nil {
			f, _ := os.Create(filepath.Join(searchRoot, sf+".jsonl"))
			searchFiles[sf] = bufio.NewWriterSize(f, 1<<20)
		}
	}
	firstTracked := true
	routeCount := 0
	trackedCount := 0
	for _, r := range results {
		if r.fam == "" {
			continue
		}
		for _, line := range strings.Split(strings.TrimSuffix(r.routes, "\n"), "\n") {
			if line == "" {
				continue
			}
			_, _ = routesFile.WriteString(line + "\n")
			routeCount++
		}
		for _, line := range strings.Split(strings.TrimSuffix(r.tracked, "\n"), "\n") {
			if line == "" {
				continue
			}
			if !firstTracked {
				_, _ = trackedFile.WriteString(",")
			}
			firstTracked = false
			_, _ = trackedFile.WriteString(line)
			trackedCount++
		}
		if w := searchFiles[r.fam]; w != nil && r.search != "" {
			_, _ = w.WriteString(r.search)
		}
		counts[r.fam] += r.count
		for k, v := range r.depts {
			depts[k] += v
		}
	}
	for _, w := range searchFiles {
		_ = w.Flush()
		_ = w.Flush()
	}
	// close search file handles? ignore; flush enough before exit
	total := routeCount
	deptNames := make([]string, 0, len(depts))
	for d := range depts {
		deptNames = append(deptNames, d)
	}
	sort.Strings(deptNames)
	deptList := make([]any, 0, len(deptNames))
	for i, d := range deptNames {
		deptList = append(deptList, map[string]any{"name": d, "url": fmt.Sprintf("/id/departments/%d", i+1)})
	}
	indexPages := []struct{ name, title, tmpl, url, search string }{
		{"index", "Fitzwilliam Museum collection explorer", "templates/index.html", "/", ""},
		{"search", "Search the collection", "templates/search.html", "/search", ""},
		{"api", "Collection API and data notes", "templates/api.html", "/api", ""},
		{"id/agent/index", "Agents", "templates/listing.html", "/id/agent/", "/search-data/agents.json"},
		{"id/exhibition/index", "Exhibitions", "templates/listing.html", "/id/exhibition/", "/search-data/exhibitions.json"},
		{"id/publication/index", "Publications", "templates/listing.html", "/id/publication/", "/search-data/publications.json"},
		{"id/terminology/index", "Terminology", "templates/listing.html", "/id/terminology/", "/search-data/terminology.json"},
		{"id/places/index", "Places", "templates/places.html", "/id/places/", ""},
		{"id/periods/index", "Periods", "templates/periods.html", "/id/periods/", ""},
		{"id/departments", "Departments", "templates/departments.html", "/id/departments", ""},
	}
	if mode == "agent" {
		indexPages[2].title = "Data and attribution notes"
		indexPages[7].tmpl = "templates/scope.html"
		indexPages[8].tmpl = "templates/scope.html"
	}
	for _, p := range indexPages {
		var ctx map[string]any
		if mode == "faithful" {
			ctx = map[string]any{"family": "index", "name": p.name, "url": p.url, "title": p.title, "meta_title": p.title, "meta_description": "Fitzwilliam Museum collection explorer — " + p.title, "counts": counts, "total_routes": total, "departments": deptList, "department_count": len(deptList), "search_file": p.search, "notice": notice, "license": "Metadata CC0; images not redistributed."}
			for k, v := range counts {
				ctx["count_"+k] = v
			}
		} else {
			ctx = map[string]any{"f": "index", "name": p.name, "u": p.url, "t": p.title, "m": "Fitzwilliam Museum collection explorer — " + p.title, "counts": counts, "department_count": len(deptList), "departments": deptList, "total": total, "search_file": p.search, "notice": notice}
			for k, v := range counts {
				ctx["c_"+k] = v
			}
		}
		_ = os.MkdirAll(filepath.Join(ctxRoot, filepath.Dir(p.name)), 0755)
		if err := writeJSON(filepath.Join(ctxRoot, p.name+".json"), ctx); err != nil {
			panic(err)
		}
		if !optional {
			_ = os.MkdirAll(filepath.Join(content, filepath.Dir(p.name)), 0755)
			_ = os.WriteFile(filepath.Join(content, p.name+".html"), nil, 0644)
		}
		if !firstTracked {
			_, _ = trackedFile.WriteString(",")
		}
		firstTracked = false
		_, _ = trackedFile.WriteString(string(encodeJSON(map[string]any{"name": p.name, "title": p.title, "template": p.tmpl})))
		trackedCount++
		_, _ = routesFile.WriteString(string(encodeJSON(map[string]any{"name": p.name, "url": p.url, "family": "index", "template": p.tmpl, "source_id": nil})) + "\n")
		routeCount++
	}
	for i, d := range deptNames {
		name := fmt.Sprintf("id/departments/%d", i+1)
		url := "/" + name
		var ctx map[string]any
		if mode == "faithful" {
			ctx = map[string]any{"family": "department", "name": name, "url": url, "title": d, "meta_title": d, "meta_description": "Fitzwilliam Museum collection department: " + d, "department": d, "notice": notice}
		} else {
			ctx = map[string]any{"f": "department", "name": name, "u": url, "t": d, "m": "Fitzwilliam Museum collection department: " + d, "dept": d, "notice": notice}
		}
		_ = os.MkdirAll(filepath.Join(ctxRoot, filepath.Dir(name)), 0755)
		if err := writeJSON(filepath.Join(ctxRoot, name+".json"), ctx); err != nil {
			panic(err)
		}
		if !optional {
			_ = os.MkdirAll(filepath.Join(content, filepath.Dir(name)), 0755)
			_ = os.WriteFile(filepath.Join(content, name+".html"), nil, 0644)
		}
		if !firstTracked {
			_, _ = trackedFile.WriteString(",")
		}
		firstTracked = false
		_, _ = trackedFile.WriteString(string(encodeJSON(map[string]any{"name": name, "title": d, "template": "templates/department.html"})))
		trackedCount++
		_, _ = routesFile.WriteString(string(encodeJSON(map[string]any{"name": name, "url": url, "family": "department", "template": "templates/department.html", "source_id": nil})) + "\n")
		routeCount++
	}
	_, _ = trackedFile.WriteString("]}\n")
	_ = trackedFile.Close()
	_ = routesFile.Close()
	if err := os.Rename(trackedTmp, trackedPath); err != nil {
		panic(err)
	}
	// summary + report
	meta := PrepMeta{Families: counts, TotalRoutes: routeCount, Departments: deptNames}
	_ = writeJSON(filepath.Join(gen, "prepare-meta.json"), meta)
	summary := map[string]any{"dataset_commit": "067324b0bf1ae73b130a47ddfbd3a314b4ba7ccc", "families": counts, "canonical_routes": routeCount, "page_families": len(counts) + 1, "departments": deptNames, "index_routes": len(indexPages) + len(deptNames), "source": "FitzwilliamMuseum/fitz-collection-raw-data CC0 metadata", "generated_at": time.Now().UTC().Format("2006-01-02T15:04:05Z")}
	_ = os.MkdirAll(filepath.Join(root, "investigation"), 0755)
	_ = writeJSON(filepath.Join(root, "investigation", "route-inventory-summary.json"), summary)
	searchBytes := int64(0)
	for _, sf := range []string{"objects", "agents", "exhibitions", "publications", "terminology"} {
		if st, err := os.Stat(filepath.Join(searchRoot, sf+".jsonl")); err == nil {
			searchBytes += st.Size()
		}
	}
	report := map[string]any{"seconds": time.Since(t0).Seconds(), "routes": routeCount, "families": counts, "content_files": trackedCount, "search_source_bytes": searchBytes, "workers": workers, "engine": "go"}
	_ = writeJSON(filepath.Join(gen, "prepare-report.json"), report)
	fmt.Printf("{\"seconds\":%.3f,\"routes\":%d,\"workers\":%d,\"engine\":\"go\"}\n", time.Since(t0).Seconds(), routeCount, workers)
	_ = content
	_ = familiesOrder
}

type multiFlag []string

func (m *multiFlag) String() string     { return strings.Join(*m, ",") }
func (m *multiFlag) Set(v string) error { *m = append(*m, v); return nil }

type changedAction struct {
	fam, rid, name, url string
	adding, deleting    bool
	ctx                 map[string]any
	srch                any
	title, tpl          string
}

func routeURL(fam, rid string) string {
	return "/" + familyDir[fam] + "/" + rid
}
func searchLineMatches(mode string, line []byte, id, url string) bool {
	needle := []byte("\"" + url + "\"")
	if !bytes.Contains(line, needle) {
		return false
	}
	if mode == "faithful" {
		var m map[string]any
		if json.Unmarshal(line, &m) != nil {
			return false
		}
		if v, ok := m["id"].(string); ok {
			return v == id
		}
		return false
	}
	var a []any
	if json.Unmarshal(line, &a) != nil || len(a) < 3 {
		return false
	}
	if v, ok := a[2].(string); ok {
		return v == id
	}
	return false
}
func updateSearchFiles(root, mode string, actions []changedAction) error {
	byFam := map[string][]changedAction{}
	for _, a := range actions {
		if a.fam == "objects" || a.fam == "agents" || a.fam == "exhibitions" || a.fam == "publications" || a.fam == "terminology" {
			byFam[a.fam] = append(byFam[a.fam], a)
		}
	}
	for fam, acts := range byFam {
		path := filepath.Join(root, "generated", "search", fam+".jsonl")
		data, _ := os.ReadFile(path)
		lines := bytes.Split(data, []byte("\n"))
		var out bytes.Buffer
		used := map[string]bool{}
		for _, line := range lines {
			if len(line) == 0 {
				continue
			}
			matched := false
			for _, a := range acts {
				if searchLineMatches(mode, line, a.rid, a.url) {
					matched = true
					if !a.deleting && a.srch != nil {
						out.Write(encodeJSON(a.srch))
						out.WriteByte('\n')
						used[a.rid] = true
					}
					break
				}
			}
			if !matched {
				out.Write(line)
				out.WriteByte('\n')
			}
		}
		for _, a := range acts {
			if a.adding && !used[a.rid] && a.srch != nil {
				out.Write(encodeJSON(a.srch))
				out.WriteByte('\n')
			}
		}
		tmp := path + ".tmp"
		if err := os.WriteFile(tmp, out.Bytes(), 0644); err != nil {
			return err
		}
		if err := os.Rename(tmp, path); err != nil {
			return err
		}
	}
	return nil
}
func writeIndexContextsIncremental(root, mode string, meta PrepMeta, optional bool) error {
	ctxRoot := filepath.Join(root, "generated", "data", "routes")
	deptList := make([]any, 0, len(meta.Departments))
	for i, d := range meta.Departments {
		deptList = append(deptList, map[string]any{"name": d, "url": fmt.Sprintf("/id/departments/%d", i+1)})
	}
	pages := []struct{ name, title, tmpl, url, search string }{
		{"index", "Fitzwilliam Museum collection explorer", "templates/index.html", "/", ""},
		{"search", "Search the collection", "templates/search.html", "/search", ""},
		{"api", "Collection API and data notes", "templates/api.html", "/api", ""},
		{"id/agent/index", "Agents", "templates/listing.html", "/id/agent/", "/search-data/agents.json"},
		{"id/exhibition/index", "Exhibitions", "templates/listing.html", "/id/exhibition/", "/search-data/exhibitions.json"},
		{"id/publication/index", "Publications", "templates/listing.html", "/id/publication/", "/search-data/publications.json"},
		{"id/terminology/index", "Terminology", "templates/listing.html", "/id/terminology/", "/search-data/terminology.json"},
		{"id/places/index", "Places", "templates/places.html", "/id/places/", ""},
		{"id/periods/index", "Periods", "templates/periods.html", "/id/periods/", ""},
		{"id/departments", "Departments", "templates/departments.html", "/id/departments", ""},
	}
	if mode == "agent" {
		pages[2].title = "Data and attribution notes"
		pages[7].tmpl = "templates/scope.html"
		pages[8].tmpl = "templates/scope.html"
	}
	for _, pg := range pages {
		var ctx map[string]any
		if mode == "faithful" {
			ctx = map[string]any{"family": "index", "name": pg.name, "url": pg.url, "title": pg.title, "meta_title": pg.title, "meta_description": "Fitzwilliam Museum collection explorer — " + pg.title, "counts": meta.Families, "total_routes": meta.TotalRoutes, "departments": deptList, "department_count": len(deptList), "search_file": pg.search, "notice": notice, "license": "Metadata CC0; images not redistributed."}
			for k, v := range meta.Families {
				ctx["count_"+k] = v
			}
		} else {
			ctx = map[string]any{"f": "index", "name": pg.name, "u": pg.url, "t": pg.title, "m": "Fitzwilliam Museum collection explorer — " + pg.title, "counts": meta.Families, "department_count": len(deptList), "departments": deptList, "total": meta.TotalRoutes, "search_file": pg.search, "notice": agentNotice}
			for k, v := range meta.Families {
				ctx["c_"+k] = v
			}
		}
		out := filepath.Join(ctxRoot, pg.name+".json")
		_ = os.MkdirAll(filepath.Dir(out), 0755)
		if err := writeJSON(out, ctx); err != nil {
			return err
		}
	}
	for i, d := range meta.Departments {
		name := fmt.Sprintf("id/departments/%d", i+1)
		url := "/" + name
		var ctx map[string]any
		if mode == "faithful" {
			ctx = map[string]any{"family": "department", "name": name, "url": url, "title": d, "meta_title": d, "meta_description": "Fitzwilliam Museum collection department: " + d, "department": d, "notice": notice}
		} else {
			ctx = map[string]any{"f": "department", "name": name, "u": url, "t": d, "m": "Fitzwilliam Museum collection department: " + d, "dept": d, "notice": agentNotice}
		}
		out := filepath.Join(ctxRoot, name+".json")
		_ = os.MkdirAll(filepath.Dir(out), 0755)
		if err := writeJSON(out, ctx); err != nil {
			return err
		}
	}
	return nil
}
func buildChangedContext(mode, fam, rawPath, rid string) (map[string]any, any, string, string, string, error) {
	d, err := loadRaw(rawPath)
	if err != nil {
		return nil, nil, "", "", "", err
	}
	var ctx map[string]any
	var srch any
	switch fam {
	case "objects":
		if mode == "faithful" {
			ctx, srch = objectContext(d, rid)
		} else {
			ctx, srch = agentObject(d, rid)
		}
	case "agents":
		if mode == "faithful" {
			ctx, srch = agentCtx(d, rid)
		} else {
			ctx, srch = agentAgent(d, rid)
		}
	case "exhibitions":
		if mode == "faithful" {
			ctx, srch = exhibitionCtx(d, rid)
		} else {
			ctx, srch = agentExhibition(d, rid)
		}
	case "publications":
		if mode == "faithful" {
			ctx, srch = publicationCtx(d, rid)
		} else {
			ctx, srch = agentPublication(d, rid)
		}
	case "terminology":
		if mode == "faithful" {
			ctx, srch = terminologyCtx(d, rid)
		} else {
			ctx, srch = agentTerminology(d, rid)
		}
	case "images":
		if mode == "faithful" {
			ctx, _ = imageCtx(d, rid)
			srch = nil
		} else {
			ctx, _ = agentImage(d, rid)
			srch = nil
		}
	case "iiif":
		if mode == "faithful" {
			ctx, _ = iiifCtx(d, rid)
			srch = nil
		} else {
			ctx, _ = agentIIIF(d, rid)
			srch = nil
		}
	}
	if mode == "faithful" {
		return ctx, srch, clean(ctx["title"]), fmt.Sprint(ctx["url"]), "templates/" + strings.TrimSuffix(fam, "s") + ".html", nil
	}
	return ctx, srch, clean(ctx["t"]), fmt.Sprint(ctx["u"]), "templates/page.html", nil
}

// splitRawTrackedEntries returns the raw JSON object slices inside the
// top-level "tracked" array without copying them (the registry is tens of MB).
func splitRawTrackedEntries(doc []byte) [][]byte {
	i := bytes.Index(doc, []byte("\"tracked\""))
	if i < 0 {
		return nil
	}
	i += len("\"tracked\"")
	for i < len(doc) && (doc[i] == ' ' || doc[i] == '\t' || doc[i] == '\n' || doc[i] == '\r') {
		i++
	}
	if i >= len(doc) || doc[i] != ':' {
		return nil
	}
	i++
	for i < len(doc) && (doc[i] == ' ' || doc[i] == '\t' || doc[i] == '\n' || doc[i] == '\r') {
		i++
	}
	if i >= len(doc) || doc[i] != '[' {
		return nil
	}
	i++
	var entries [][]byte
	for {
		for i < len(doc) && (doc[i] == ' ' || doc[i] == '\t' || doc[i] == '\n' || doc[i] == '\r') {
			i++
		}
		if i >= len(doc) {
			return nil
		}
		if doc[i] == ']' {
			return entries
		}
		if doc[i] != '{' {
			return nil
		}
		start := i
		depth := 0
		inString := false
		escaped := false
		for ; i < len(doc); i++ {
			c := doc[i]
			if inString {
				if escaped {
					escaped = false
				} else if c == '\\' {
					escaped = true
				} else if c == '"' {
					inString = false
				}
				continue
			}
			if c == '"' {
				inString = true
				continue
			}
			if c == '{' {
				depth++
			} else if c == '}' {
				depth--
				if depth == 0 {
					i++
					break
				}
			}
		}
		if depth != 0 {
			return nil
		}
		entries = append(entries, doc[start:i])
		for i < len(doc) && (doc[i] == ' ' || doc[i] == '\t' || doc[i] == '\n' || doc[i] == '\r') {
			i++
		}
		if i < len(doc) && doc[i] == ',' {
			i++
			continue
		}
		if i < len(doc) && doc[i] == ']' {
			return entries
		}
		return nil
	}
}

func runIncremental(root, mode string, changed []string, workers int, force bool) {
	t0 := time.Now()
	gen := filepath.Join(root, "generated")
	ctxRoot := filepath.Join(gen, "data", "routes")
	contentRoot := filepath.Join(root, "content")
	// load existing meta (fallback from tracked/routes if absent)
	var meta PrepMeta
	if b, err := os.ReadFile(filepath.Join(gen, "prepare-meta.json")); err == nil {
		_ = json.Unmarshal(b, &meta)
	}
	if meta.Families == nil {
		meta.Families = map[string]int{}
	}
	optional := false
	if b, err := os.ReadFile(filepath.Join(root, ".nift", "config.json")); err == nil {
		var m map[string]any
		if json.Unmarshal(b, &m) == nil {
			if cm := asMap(m["config"]); cm != nil {
				if v, ok := cm["optional-content"].(bool); ok {
					optional = v
				}
			}
		}
	}
	var actions []changedAction
	addedOrDeleted := false
	famByDir := map[string]string{"objects-json": "objects", "agents-json": "agents", "exhibitions-json": "exhibitions", "publications-json": "publications", "terminology-json": "terminology", "images-json": "images", "iiif-json": "iiif"}
	for _, rawPath := range changed {
		dirName := filepath.Base(filepath.Dir(rawPath))
		fam, ok := famByDir[dirName]
		if !ok {
			continue
		}
		stem := strings.TrimSuffix(filepath.Base(rawPath), ".json")
		rid := stem
		if fam == "objects" {
			rid = strings.TrimPrefix(stem, "object-")
		}
		name := familyDir[fam] + "/" + rid
		url := routeURL(fam, rid)
		_, statErr := os.Stat(rawPath)
		exists := statErr == nil
		ctxPath := filepath.Join(ctxRoot, name+".json")
		_, ctxErr := os.Stat(ctxPath)
		hadCtx := ctxErr == nil
		if !exists {
			if !hadCtx {
				continue
			} // already absent
			actions = append(actions, changedAction{fam: fam, rid: rid, name: name, url: url, deleting: true, adding: false})
			addedOrDeleted = true
			_ = os.Remove(ctxPath)
			if !optional {
				_ = os.Remove(filepath.Join(contentRoot, name+".html"))
			}
			_ = os.Remove(filepath.Join(root, "public", name+".html"))
			_ = os.Remove(filepath.Join(root, ".nift", "public", name+".info.json"))
			if meta.Families[fam] > 0 {
				meta.Families[fam]--
			}
			meta.TotalRoutes--
			continue
		}
		ctx, srch, title, _, tpl, err := buildChangedContext(mode, fam, rawPath, rid)
		if err != nil {
			continue
		}
		// faithful template map for families whose singular differs
		if mode == "faithful" {
			switch fam {
			case "objects":
				tpl = "templates/object.html"
			case "exhibitions":
				tpl = "templates/exhibition.html"
			case "publications":
				tpl = "templates/publication.html"
			case "terminology":
				tpl = "templates/terminology.html"
			case "agents":
				tpl = "templates/agent.html"
			case "images":
				tpl = "templates/image.html"
			case "iiif":
				tpl = "templates/iiif.html"
			}
		}
		act := changedAction{fam: fam, rid: rid, name: name, url: url, adding: !hadCtx, deleting: false, ctx: ctx, srch: srch, title: title, tpl: tpl}
		actions = append(actions, act)
		_ = os.MkdirAll(filepath.Dir(ctxPath), 0755)
		if err := writeJSON(ctxPath, ctx); err != nil {
			panic(err)
		}
		if !optional {
			cpath := filepath.Join(contentRoot, name+".html")
			_ = os.MkdirAll(filepath.Dir(cpath), 0755)
			_ = os.WriteFile(cpath, nil, 0644)
		}
		if act.adding {
			addedOrDeleted = true
			meta.Families[fam]++
			meta.TotalRoutes++
		}
	}
	if addedOrDeleted {
		// tracked.json: raw-entry rewrite avoids allocating a map per entry for
		// hundreds of thousands of unchanged records.
		trackedPath := filepath.Join(root, ".nift", "tracked.json")
		trackedRaw, _ := os.ReadFile(trackedPath)
		rawEntries := splitRawTrackedEntries(trackedRaw)
		entryName := func(raw []byte) string {
			key := []byte("\"name\":")
			i := bytes.Index(raw, key)
			if i < 0 {
				return ""
			}
			i += len(key)
			for i < len(raw) && (raw[i] == ' ' || raw[i] == '\t' || raw[i] == '\n' || raw[i] == '\r') {
				i++
			}
			if i >= len(raw) || raw[i] != '"' {
				return ""
			}
			i++
			start := i
			for i < len(raw) {
				if raw[i] == '\\' {
					i += 2
					continue
				}
				if raw[i] == '"' {
					break
				}
				i++
			}
			if i >= len(raw) {
				return ""
			}
			return string(raw[start:i])
		}
		deleteNames := make(map[string]bool, len(actions))
		for _, a := range actions {
			if a.deleting {
				deleteNames[a.name] = true
			}
		}
		var tb bytes.Buffer
		tb.Grow(len(trackedRaw) + 256)
		tb.WriteString("{\"tracked\":[")
		wrote := false
		for _, raw := range rawEntries {
			if deleteNames[entryName(raw)] {
				continue
			}
			if wrote {
				tb.WriteByte(',')
			}
			wrote = true
			tb.Write(raw)
		}
		for _, a := range actions {
			if a.adding {
				if wrote {
					tb.WriteByte(',')
				}
				wrote = true
				tb.Write(encodeJSON(map[string]any{"name": a.name, "title": a.title, "template": a.tpl}))
			}
		}
		tb.WriteString("]}\n")
		_ = os.WriteFile(trackedPath+".tmp", tb.Bytes(), 0644)
		_ = os.Rename(trackedPath+".tmp", trackedPath)
		// routes.jsonl
		routesPath := filepath.Join(gen, "routes.jsonl")
		rb, _ := os.ReadFile(routesPath)
		lines := bytes.Split(rb, []byte("\n"))
		var rout bytes.Buffer
		seen := map[string]bool{}
		for _, line := range lines {
			if len(line) == 0 {
				continue
			}
			keep := true
			matchedName := ""
			for _, a := range actions {
				if bytes.Contains(line, []byte("\"name\":\""+a.name+"\"")) {
					keep = false
					matchedName = a.name
					if a.adding {
						out := map[string]any{"name": a.name, "url": a.url, "family": a.fam, "template": a.tpl}
						if mode == "faithful" {
							out["source_id"] = a.ctx["source_id"]
						} else {
							out["source_id"] = a.ctx["i"]
						}
						rout.Write(encodeJSON(out))
						rout.WriteByte('\n')
						seen[matchedName] = true
					}
					break
				}
			}
			if keep {
				rout.Write(line)
				rout.WriteByte('\n')
			}
		}
		for _, a := range actions {
			if a.adding && !seen[a.name] {
				out := map[string]any{"name": a.name, "url": a.url, "family": a.fam, "template": a.tpl}
				if mode == "faithful" {
					out["source_id"] = a.ctx["source_id"]
				} else {
					out["source_id"] = a.ctx["i"]
				}
				rout.Write(encodeJSON(out))
				rout.WriteByte('\n')
			}
		}
		_ = os.WriteFile(routesPath+".tmp", rout.Bytes(), 0644)
		_ = os.Rename(routesPath+".tmp", routesPath)
		// departments: recompute from index old meta? For simplicity keep existing departments; object add new department rare; we'll keep existing list.
		_ = os.MkdirAll(gen, 0755)
		_ = writeJSON(filepath.Join(gen, "prepare-meta.json"), meta)
		_ = writeIndexContextsIncremental(root, mode, meta, optional)
	}
	if err := updateSearchFiles(root, mode, actions); err != nil {
		panic(err)
	}
	fmt.Printf("{\"incremental\":true,\"changed\":%d,\"seconds\":%.3f,\"engine\":\"go\"}\n", len(actions), time.Since(t0).Seconds())
}
