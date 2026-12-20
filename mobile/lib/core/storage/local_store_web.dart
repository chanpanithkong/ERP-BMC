import 'package:web/web.dart' as web;

import 'local_store.dart';

LocalStore createLocalStore() => _WebLocalStore();

class _WebLocalStore implements LocalStore {
  @override
  Future<void> init() async {}

  @override
  String? getString(String key) {
    try {
      return web.window.localStorage.getItem(key);
    } catch (_) {
      return null;
    }
  }

  @override
  Future<void> setString(String key, String value) async {
    try {
      web.window.localStorage.setItem(key, value);
    } catch (_) {}
  }

  @override
  Future<void> remove(String key) async {
    try {
      web.window.localStorage.removeItem(key);
    } catch (_) {}
  }
}
