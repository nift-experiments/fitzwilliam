<?php
namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\View;

class RecordController extends Controller
{
    private array $map = [
        'object' => ['objects', 'objects-json', 'object-', 'Fitzwilliam Museum object'],
        'agent' => ['agents', 'agents-json', '', 'Fitzwilliam Museum agent record'],
        'exhibition' => ['exhibitions', 'exhibitions-json', '', 'Fitzwilliam Museum exhibition'],
        'publication' => ['publications', 'publications-json', '', 'Fitzwilliam Museum publication'],
        'terminology' => ['terminology', 'terminology-json', '', 'Fitzwilliam Museum terminology record'],
        'image' => ['images', 'images-json', '', 'Fitzwilliam Museum image metadata record'],
        'iiif' => ['iiif', 'iiif-json', '', 'Fitzwilliam Museum IIIF metadata record'],
    ];
    private function clean($v): string {
        if (is_array($v)) {
            $parts = [];
            foreach ($v as $x) { $s = $this->clean($x); if ($s !== '') $parts[] = $s; }
            return implode('; ', $parts);
        }
        if (is_object($v)) $v = (array)$v;
        if (is_array($v)) {
            foreach (['value','summary_title','name','title','text','location'] as $k) if (isset($v[$k])) return $this->clean($v[$k]);
            return '';
        }
        if ($v === null) return '';
        $s = html_entity_decode(strip_tags((string)$v), ENT_QUOTES | ENT_HTML5, 'UTF-8');
        return trim(preg_replace('/\s+/', ' ', $s));
    }
    private function first($v) { return is_array($v) && array_is_list($v) ? ($v[0] ?? null) : $v; }
    private function findFirst(array $data, array $keys) {
        $found = null;
        $walk = function($x) use (&$walk, &$found, $keys) {
            if ($found !== null) return;
            if (is_array($x)) {
                foreach ($x as $k => $v) {
                    if (in_array($k, $keys, true) && $v !== null && $v !== '' && $v !== []) { $found = $v; return; }
                    $walk($v);
                    if ($found !== null) return;
                }
            }
        };
        $walk($data); return $found;
    }
    public function object(string $id) { return $this->render('object', $id); }
    public function agent(string $id) { return $this->render('agent', $id); }
    public function exhibition(string $id) { return $this->render('exhibition', $id); }
    public function publication(string $id) { return $this->render('publication', $id); }
    public function terminology(string $id) { return $this->render('terminology', $id); }
    public function image(string $id) { return $this->render('image', $id); }
    public function iiif(string $id) { return $this->render('iiif', $id); }
    public function home() {
        return response()->view('baseline.record', [
            'title' => 'Fitzwilliam collection baseline', 'family' => 'home', 'id' => '',
            'description' => ['Bounded local Laravel baseline adapter for serving comparison; not the live museum service.'],
            'fields' => [], 'canonical' => '/'
        ]);
    }
    private function render(string $family, string $id) {
        $rawDir = ($_SERVER['FITZ_RAW_DIR'] ?? getenv('FITZ_RAW_DIR')) ?: '/root/upstream/raw-data/json';
        [$fam, $dir, $prefix, $label] = $this->map[$family];
        $file = $rawDir . '/' . $dir . '/' . $prefix . $id . '.json';
        if (!is_file($file)) abort(404);
        $wrapped = json_decode(file_get_contents($file), true);
        $d = $wrapped['data'] ?? [];
        $title = $this->clean($this->first($this->findFirst($d, ['title'])) ?: ($d['summary_title'] ?? null)) ?: ($label . ' ' . $id);
        $desc = [];
        foreach (($d['description'] ?? []) as $x) { $s = $this->clean(is_array($x) && isset($x['value']) ? $x['value'] : $x); if ($s !== '') $desc[] = $s; }
        $fields = [];
        $fields['Identifier'] = $id;
        if ($family === 'object') {
            foreach (($d['identifier'] ?? []) as $ident) {
                if (is_array($ident) && !empty($ident['accession_number'])) { $fields['Accession number'] = $this->clean($ident['accession_number']); break; }
            }
            if (!empty($d['department'])) $fields['Department'] = $this->clean($d['department']);
            if (!empty($d['summary'])) $fields['Object type'] = $this->clean($this->first($d['summary']['summary_title'] ?? $d['summary']));
            $makers = [];
            foreach (($d['lifecycle']['creation']['maker']['maker'] ?? []) as $k => $v) { if (is_array($v) && isset($v['summary_title'])) $makers[] = $this->clean($v['summary_title']); }
            if (isset($d['lifecycle']['creation']['maker']['maker']['summary_title'])) $makers[] = $this->clean($d['lifecycle']['creation']['maker']['maker']['summary_title']);
            if ($makers) $fields['Makers'] = implode('; ', array_unique($makers));
            if (!empty($d['lifecycle']['creation']['date'])) $fields['Date'] = $this->clean($this->first($d['lifecycle']['creation']['date']));
        }
        if (!empty($d['URI'])) $fields['Source record'] = $this->clean($this->first($d['URI']));
        $url = request()->path(); $canonical = '/' . $url;
        return response()->view('baseline.record', [
            'title' => $title, 'family' => $family, 'id' => $id, 'description' => $desc,
            'fields' => $fields, 'canonical' => $canonical
        ]);
    }
}
