import 'dart:convert';
import 'dart:io';

import 'package:crypto/crypto.dart';
import 'package:path_provider/path_provider.dart';

class CacheEntry {
  const CacheEntry(this.data, this.savedAt);

  final Object? data;
  final DateTime savedAt;
}

/// Last good answers from the API, kept on the phone so screens open instantly and still
/// work on a weak or missing connection. Holds public directory data and the patient's own
/// appointments only; it is wiped on logout.
abstract class CacheStore {
  Future<CacheEntry?> read(String key);
  Future<void> write(String key, Object? data);
  Future<void> clear();
}

class FileCacheStore implements CacheStore {
  FileCacheStore({
    this.maxEntries = 300,
    Future<Directory> Function()? directory,
  }) : _directory = directory ?? _defaultDirectory;

  final int maxEntries;
  final Future<Directory> Function() _directory;
  Directory? _dir;

  static Future<Directory> _defaultDirectory() async {
    final base = await getApplicationSupportDirectory();
    return Directory('${base.path}/api-cache');
  }

  Future<Directory> get _root async {
    final dir = _dir ??= await _directory();
    if (!dir.existsSync()) await dir.create(recursive: true);
    return dir;
  }

  Future<File> _file(String key) async {
    final name = sha256.convert(utf8.encode(key)).toString().substring(0, 32);
    return File('${(await _root).path}/$name.json');
  }

  @override
  Future<CacheEntry?> read(String key) async {
    try {
      final file = await _file(key);
      if (!file.existsSync()) return null;
      final json =
          jsonDecode(await file.readAsString()) as Map<String, dynamic>;
      if (json['key'] != key) return null;
      return CacheEntry(
        json['data'],
        DateTime.parse(json['saved_at'] as String),
      );
    } on Object {
      return null; // A damaged file (power cut mid-write) is just a cache miss.
    }
  }

  @override
  Future<void> write(String key, Object? data) async {
    final file = await _file(key);
    final tmp = File('${file.path}.tmp');
    await tmp.writeAsString(
      jsonEncode({
        'key': key,
        'saved_at': DateTime.now().toUtc().toIso8601String(),
        'data': data,
      }),
      flush: true,
    );
    await tmp.rename(file.path);
    await _trim();
  }

  Future<void> _trim() async {
    final files = (await _root).listSync().whereType<File>().toList();
    if (files.length <= maxEntries) return;
    files.sort((a, b) => a.lastModifiedSync().compareTo(b.lastModifiedSync()));
    for (final file in files.take(files.length - maxEntries)) {
      await file.delete();
    }
  }

  @override
  Future<void> clear() async {
    final dir = await _root;
    if (dir.existsSync()) await dir.delete(recursive: true);
  }
}

class MemoryCacheStore implements CacheStore {
  final Map<String, CacheEntry> entries = {};

  @override
  Future<CacheEntry?> read(String key) async => entries[key];

  @override
  Future<void> write(String key, Object? data) async =>
      entries[key] = CacheEntry(jsonDecode(jsonEncode(data)), DateTime.now());

  @override
  Future<void> clear() async => entries.clear();
}
