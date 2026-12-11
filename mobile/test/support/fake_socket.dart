import 'dart:async';
import 'dart:convert';

import 'package:sehati_patient/live/live_position.dart';

/// An in-memory WebSocket server side: tests push messages and close it.
class FakeSocket implements LiveSocket {
  final _controller = StreamController<dynamic>();
  final opened = <Uri>[];
  bool closed = false;

  @override
  Future<void> get ready async {}

  @override
  Stream<dynamic> get stream => _controller.stream;

  void push(Map<String, dynamic> message) =>
      _controller.add(jsonEncode(message));

  /// The server dropped the connection.
  Future<void> drop() => _controller.close();

  @override
  Future<void> close() async {
    closed = true;
    if (!_controller.isClosed) await _controller.close();
  }
}

class FailingSocket implements LiveSocket {
  @override
  Future<void> get ready => Future.error(StateError('blocked'));

  @override
  Stream<dynamic> get stream => const Stream.empty();

  @override
  Future<void> close() async {}
}
