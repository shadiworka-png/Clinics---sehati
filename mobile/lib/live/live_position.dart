import 'dart:async';
import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

import '../app/config.dart';
import '../app/providers.dart';

class Position {
  const Position({
    required this.queueStatus,
    required this.status,
    required this.queueNumber,
    required this.servingNumber,
    required this.ahead,
    required this.waitMin,
    required this.waitMax,
  });

  factory Position.fromJson(Map<String, dynamic> json) => Position(
    queueStatus: json['queue_status'] as String,
    status: json['status'] as String,
    queueNumber: json['queue_number'] as int?,
    servingNumber: json['serving_number'] as int?,
    ahead: json['ahead'] as int?,
    waitMin: json['wait_min'] as int?,
    waitMax: json['wait_max'] as int?,
  );

  final String queueStatus;
  final String status;
  final int? queueNumber;
  final int? servingNumber;
  final int? ahead;
  final int? waitMin;
  final int? waitMax;
}

enum LiveMode { connecting, live, polling }

class LiveState {
  const LiveState(this.position, this.mode);

  final Position? position;
  final LiveMode mode;
}

/// The little of a WebSocket the live page needs; tests use an in-memory one.
abstract class LiveSocket {
  Future<void> get ready;
  Stream<dynamic> get stream;
  Future<void> close();
}

class _ChannelSocket implements LiveSocket {
  _ChannelSocket(this._channel);

  final WebSocketChannel _channel;

  @override
  Future<void> get ready => _channel.ready;

  @override
  Stream<dynamic> get stream => _channel.stream;

  @override
  Future<void> close() async => _channel.sink.close();
}

typedef SocketConnector = LiveSocket Function(Uri uri);

final socketConnectorProvider = Provider<SocketConnector>(
  (ref) =>
      (uri) => _ChannelSocket(WebSocketChannel.connect(uri)),
);

/// How often to poll when the WebSocket is not available.
final pollIntervalProvider = Provider<Duration>(
  (ref) => const Duration(seconds: 15),
);

/// How long to wait before trying the WebSocket again after it closed.
final socketRetryProvider = Provider<Duration>(
  (ref) => const Duration(seconds: 30),
);

Uri liveSocketUri(String apiBaseUrl, int appointmentId, String ticket) {
  final base = Uri.parse(apiBaseUrl);
  return base.replace(
    scheme: base.scheme == 'https' ? 'wss' : 'ws',
    path: '/ws/appointments/$appointmentId/',
    queryParameters: {'ticket': ticket},
  );
}

/// The patient's place in today's line, kept current over a WebSocket when it can connect
/// and by a small ETag poll otherwise (weak networks, blocked sockets). Same approach as
/// the web page.
class LivePosition extends Notifier<LiveState> {
  LivePosition(this.appointmentId);

  final int appointmentId;
  Timer? _poll;
  Timer? _retry;
  LiveSocket? _socket;
  StreamSubscription<dynamic>? _messages;
  String? _etag;
  bool _stopped = false;

  @override
  LiveState build() {
    _stopped = false;
    ref.onDispose(_stop);
    Future.microtask(() {
      _startPolling();
      _connect();
    });
    return const LiveState(null, LiveMode.connecting);
  }

  void _emit(Position? position, LiveMode mode) {
    if (_stopped) return;
    state = LiveState(position ?? state.position, mode);
  }

  void _startPolling() {
    if (_stopped || _poll != null) return;
    _emit(null, state.mode == LiveMode.live ? LiveMode.polling : state.mode);
    unawaited(_tick());
    _poll = Timer.periodic(ref.read(pollIntervalProvider), (_) => _tick());
  }

  void _stopPolling() {
    _poll?.cancel();
    _poll = null;
  }

  Future<void> _tick() async {
    try {
      final response = await ref
          .read(apiClientProvider)
          .dio
          .get<Map<String, dynamic>>(
            'appointments/$appointmentId/live/',
            options: Options(
              headers: {'If-None-Match': ?_etag},
              validateStatus: (code) =>
                  code != null && (code < 300 || code == 304),
            ),
          );
      if (_stopped) return;
      _etag = response.headers.value('etag') ?? _etag;
      final body = response.data;
      final mode = _socket == null ? LiveMode.polling : state.mode;
      if (response.statusCode != 304 && body != null) {
        _emit(Position.fromJson(body), mode);
      } else {
        _emit(null, mode);
      }
    } on Object {
      // Weak network: keep the last known position and try again on the next tick.
      if (!_stopped && _socket == null) _emit(null, LiveMode.polling);
    }
  }

  Future<void> _connect() async {
    if (_stopped) return;
    try {
      final ticket = await ref
          .read(apiClientProvider)
          .postJson('ws-ticket/', const {});
      if (_stopped) return;
      final uri = liveSocketUri(
        AppConfig.apiBaseUrl,
        appointmentId,
        ticket['ticket'] as String,
      );
      final socket = ref.read(socketConnectorProvider)(uri);
      _socket = socket;
      await socket.ready;
      if (_stopped) {
        await socket.close();
        return;
      }
      _stopPolling();
      _emit(null, LiveMode.live);
      _messages = socket.stream.listen(
        (raw) {
          final message = jsonDecode(raw as String) as Map<String, dynamic>;
          if (message['type'] == 'position') {
            _emit(Position.fromJson(message), LiveMode.live);
          }
        },
        onDone: _socketClosed,
        onError: (_) => _socketClosed(),
        cancelOnError: true,
      );
    } on Object {
      _socketClosed();
    }
  }

  void _socketClosed() {
    _socket = null;
    unawaited(_messages?.cancel());
    _messages = null;
    if (_stopped) return;
    _startPolling();
    _emit(null, LiveMode.polling);
    _retry?.cancel();
    _retry = Timer(ref.read(socketRetryProvider), () {
      if (!_stopped && _socket == null) unawaited(_connect());
    });
  }

  void _stop() {
    _stopped = true;
    _stopPolling();
    _retry?.cancel();
    unawaited(_messages?.cancel());
    unawaited(_socket?.close());
    _socket = null;
  }
}

final livePositionProvider = NotifierProvider.autoDispose
    .family<LivePosition, LiveState, int>(LivePosition.new);
