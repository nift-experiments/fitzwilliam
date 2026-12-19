<?php
use Illuminate\Support\Facades\Route;
use App\Http\Controllers\RecordController;
Route::get('/', [RecordController::class, 'home']);
Route::get('/id/object/{id}', [RecordController::class, 'object']);
Route::get('/id/agent/{id}', [RecordController::class, 'agent']);
Route::get('/id/exhibition/{id}', [RecordController::class, 'exhibition']);
Route::get('/id/publication/{id}', [RecordController::class, 'publication']);
Route::get('/id/terminology/{id}', [RecordController::class, 'terminology']);
Route::get('/id/image/{id}', [RecordController::class, 'image']);
Route::get('/id/image/iiif/{id}', [RecordController::class, 'iiif']);
