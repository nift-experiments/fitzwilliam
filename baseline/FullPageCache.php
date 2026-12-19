<?php
namespace App\Http\Middleware;

use Closure;
use Illuminate\Http\Request;

class FullPageCache
{
    public function handle(Request $request, Closure $next)
    {
        if ((($_SERVER['FITZ_PAGE_CACHE'] ?? getenv('FITZ_PAGE_CACHE')) !== '1') || !$request->isMethod('GET')) return $next($request);
        $key = sha1($request->getPathInfo());
        $dir = storage_path('app/pagecache');
        if (!is_dir($dir)) @mkdir($dir, 0775, true);
        $file = $dir . '/' . $key . '.html';
        if (is_file($file)) {
            return response(file_get_contents($file), 200, ['Content-Type' => 'text/html; charset=UTF-8', 'X-Page-Cache' => 'hit']);
        }
        $response = $next($request);
        if ($response->getStatusCode() === 200 && str_contains((string)$response->headers->get('Content-Type'), 'text/html')) {
            @file_put_contents($file, $response->getContent());
            $response->headers->set('X-Page-Cache', 'miss');
        }
        return $response;
    }
}
