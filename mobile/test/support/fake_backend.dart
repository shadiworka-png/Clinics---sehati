import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';

typedef Handler = FakeReply Function(
  RequestOptions request,
  Map<String, dynamic>? body,
);

class FakeReply {
  const FakeReply(this.status, [this.body, this.headers = const {}]);
  final int status;
  final Object? body;
  final Map<String, String> headers;
}

/// An in-memory Sehati API for tests: routes are "METHOD path" (path relative to /api/v1/).
class FakeBackend implements HttpClientAdapter {
  final Map<String, Handler> routes = {};
  final List<RequestOptions> calls = [];

  /// Throw a connection error for every call (simulates no network).
  bool offline = false;

  void on(String route, Handler handler) => routes[route] = handler;

  void reply(String route, int status, [Object? body]) =>
      routes[route] = (_, _) => FakeReply(status, body);

  List<String> get paths => calls.map(route).toList();

  /// "METHOD path" without the /api/v1/ prefix and the query string.
  static String route(RequestOptions options) {
    final path = options.uri.path.replaceFirst(RegExp(r'^/api/v1/'), '');
    return '${options.method} $path';
  }

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    calls.add(options);
    if (offline) {
      throw DioException.connectionError(
        requestOptions: options,
        reason: 'offline',
      );
    }
    final key = route(options);
    final handler = routes[key];
    if (handler == null) {
      return ResponseBody.fromString(
        '{"detail":"not found"}',
        404,
        headers: _json,
      );
    }
    Map<String, dynamic>? body;
    if (options.data is Map) {
      body = Map<String, dynamic>.from(options.data as Map);
    }
    final reply = handler(options, body);
    return ResponseBody.fromString(
      reply.body == null ? '' : jsonEncode(reply.body),
      reply.status,
      headers: {
        ..._json,
        for (final h in reply.headers.entries) h.key: [h.value],
      },
    );
  }

  static const _json = {
    Headers.contentTypeHeader: [Headers.jsonContentType],
  };

  @override
  void close({bool force = false}) {}
}
