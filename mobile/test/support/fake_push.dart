import 'dart:async';

import 'package:sehati_patient/push/push_client.dart';

class FakePushClient implements PushClient {
  final _registered = StreamController<String>.broadcast();
  final foreground = StreamController<PushMessage>.broadcast();
  final opened = StreamController<PushMessage>.broadcast();
  PushMessage? initial;
  String id = 'fid-123';
  int permissionAsks = 0;
  bool isRegistered = false;

  @override
  bool get available => true;

  @override
  String platform = 'android';

  @override
  Future<bool> requestPermission() async {
    permissionAsks++;
    return true;
  }

  @override
  Future<void> register() async {
    isRegistered = true;
    _registered.add(id);
  }

  @override
  Stream<String> get onRegistered => _registered.stream;

  @override
  Future<void> unregister() async => isRegistered = false;

  @override
  Stream<PushMessage> get onForeground => foreground.stream;

  @override
  Stream<PushMessage> get onOpened => opened.stream;

  @override
  Future<PushMessage?> initialMessage() async => initial;
}
