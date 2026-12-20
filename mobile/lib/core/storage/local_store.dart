import 'local_store_stub.dart'
    if (dart.library.io) 'local_store_io.dart'
    if (dart.library.js_interop) 'local_store_web.dart';

abstract class LocalStore {
  factory LocalStore() => createLocalStore();

  static LocalStore memory([Map<String, String>? seed]) => MemoryLocalStore(seed);

  Future<void> init();
  String? getString(String key);
  Future<void> setString(String key, String value);
  Future<void> remove(String key);
}

class MemoryLocalStore implements LocalStore {
  MemoryLocalStore([Map<String, String>? seed])
      : _map = Map<String, String>.from(seed ?? const {});

  final Map<String, String> _map;

  @override
  Future<void> init() async {}

  @override
  String? getString(String key) => _map[key];

  @override
  Future<void> setString(String key, String value) async {
    _map[key] = value;
  }

  @override
  Future<void> remove(String key) async {
    _map.remove(key);
  }
}
