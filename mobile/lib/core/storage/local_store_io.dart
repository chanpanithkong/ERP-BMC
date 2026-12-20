import 'dart:convert';
import 'dart:io';

import 'local_store.dart';

LocalStore createLocalStore() => _IoLocalStore();

class _IoLocalStore implements LocalStore {
  final Map<String, String> _cache = <String, String>{};
  File? _file;

  @override
  Future<void> init() async {
    try {
      final baseDir = Platform.environment['APPDATA'] ??
          Platform.environment['HOME'] ??
          Directory.systemTemp.path;
      final dir = Directory('$baseDir${Platform.pathSeparator}.ict_bmc_customer');
      if (!dir.existsSync()) {
        dir.createSync(recursive: true);
      }
      _file = File('${dir.path}${Platform.pathSeparator}prefs.json');
      if (_file!.existsSync()) {
        final raw = await _file!.readAsString();
        final decoded = jsonDecode(raw);
        if (decoded is Map) {
          for (final entry in decoded.entries) {
            if (entry.value != null) {
              _cache[entry.key.toString()] = entry.value.toString();
            }
          }
        }
      }
    } catch (_) {
      // Fallback to in-memory cache if filesystem is sandboxed/read-only.
    }
  }

  @override
  String? getString(String key) => _cache[key];

  @override
  Future<void> setString(String key, String value) async {
    _cache[key] = value;
    await _flush();
  }

  @override
  Future<void> remove(String key) async {
    _cache.remove(key);
    await _flush();
  }

  Future<void> _flush() async {
    final file = _file;
    if (file == null) return;
    try {
      await file.writeAsString(jsonEncode(_cache));
    } catch (_) {
      // Ignore transient disk flush errors.
    }
  }
}
