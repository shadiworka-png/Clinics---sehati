import 'dart:async';

import 'package:dio/dio.dart';

import '../auth/token_store.dart';
import 'api_error.dart';

/// The single HTTP client for the Sehati API (`/api/v1/`).
///
/// - Adds the access token to every request.
/// - On a 401, refreshes the session once (rotating refresh token) and retries; if the
///   refresh fails the session is cleared and [onSignedOut] runs.
/// - Short timeouts suited to weak mobile networks; responses are gzip-compressed by the
///   server and decoded by the platform.
class ApiClient {
  ApiClient({
    required String baseUrl,
    required this.tokens,
    HttpClientAdapter? adapter,
    this.onSignedOut,
  }) : dio = Dio(_options(baseUrl)),
       _refreshDio = Dio(_options(baseUrl)) {
    if (adapter != null) {
      dio.httpClientAdapter = adapter;
      _refreshDio.httpClientAdapter = adapter;
    }
    dio.interceptors.add(
      QueuedInterceptorsWrapper(onRequest: _addToken, onError: _refreshOn401),
    );
  }

  final Dio dio;
  final Dio _refreshDio;
  final TokenStore tokens;
  void Function()? onSignedOut;

  static BaseOptions _options(String baseUrl) => BaseOptions(
    baseUrl: '${baseUrl.replaceAll(RegExp(r'/+$'), '')}/api/v1/',
    connectTimeout: const Duration(seconds: 10),
    receiveTimeout: const Duration(seconds: 20),
    sendTimeout: const Duration(seconds: 20),
    headers: {'Accept': 'application/json'},
    contentType: Headers.jsonContentType,
  );

  static const _skipAuth = 'skipAuth';
  static const _retried = 'retried';

  Future<void> _addToken(
    RequestOptions options,
    RequestInterceptorHandler handler,
  ) async {
    if (options.extra[_skipAuth] != true) {
      final current = await tokens.read();
      if (current != null) {
        options.headers['Authorization'] = 'Bearer ${current.access}';
      }
    }
    handler.next(options);
  }

  Future<void> _refreshOn401(
    DioException error,
    ErrorInterceptorHandler handler,
  ) async {
    final options = error.requestOptions;
    final current = await tokens.read();
    if (error.response?.statusCode != 401 ||
        options.extra[_skipAuth] == true ||
        options.extra[_retried] == true ||
        current == null) {
      return handler.next(error);
    }
    // Another queued request may already have refreshed while this one waited.
    final sentWith = options.headers['Authorization'];
    var fresh = current;
    if (sentWith == 'Bearer ${current.access}') {
      try {
        final response = await _refreshDio.post<Map<String, dynamic>>(
          'auth/token/refresh/',
          data: {'refresh': current.refresh},
        );
        final body = response.data!;
        fresh = Tokens(
          access: body['access'] as String,
          refresh: (body['refresh'] as String?) ?? current.refresh,
        );
        await tokens.write(fresh);
      } on DioException catch (refreshError) {
        if (refreshError.response != null) {
          await tokens.clear();
          onSignedOut?.call();
        }
        return handler.next(error);
      }
    }
    try {
      options.headers['Authorization'] = 'Bearer ${fresh.access}';
      options.extra[_retried] = true;
      handler.resolve(await dio.fetch<dynamic>(options));
    } on DioException catch (retryError) {
      handler.next(retryError);
    }
  }

  /// Runs [call] and turns any failure into an [ApiError].
  Future<T> guard<T>(Future<T> Function() call) async {
    try {
      return await call();
    } catch (e) {
      throw ApiError.from(e);
    }
  }

  Future<Map<String, dynamic>> getJson(
    String path, {
    Map<String, dynamic>? query,
  }) => guard(() async {
    final response = await dio.get<Map<String, dynamic>>(
      path,
      queryParameters: query,
    );
    return response.data ?? const {};
  });

  /// GET returning whatever JSON the endpoint sends (object or list).
  Future<Object?> getAny(String path) => guard(() async {
    final response = await dio.get<Object?>(path);
    return response.data;
  });

  Future<Map<String, dynamic>> postJson(
    String path, [
    Object? body,
    bool auth = true,
  ]) => guard(() async {
    final response = await dio.post<dynamic>(
      path,
      data: body,
      options: Options(extra: {_skipAuth: !auth}),
    );
    final data = response.data;
    return data is Map<String, dynamic> ? data : const {};
  });

  Future<Map<String, dynamic>> putJson(String path, Object body) =>
      guard(() async {
        final response = await dio.put<Map<String, dynamic>>(path, data: body);
        return response.data ?? const {};
      });

  Future<Map<String, dynamic>> patchJson(String path, Object body) => guard(
    () async {
      final response = await dio.patch<Map<String, dynamic>>(path, data: body);
      return response.data ?? const {};
    },
  );
}
