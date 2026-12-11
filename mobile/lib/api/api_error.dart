import 'package:dio/dio.dart';

/// A failed API call, reduced to what the screens need: an optional machine code and an
/// Arabic message from the server (the backend already answers in Arabic).
class ApiError implements Exception {
  const ApiError({
    this.status,
    this.code,
    this.message,
    this.offline = false,
    this.fields,
  });

  final int? status;
  final String? code;
  final String? message;

  /// True when the server could not be reached at all (no network, timeout).
  final bool offline;

  /// Field errors from a 400 response, e.g. {"phone": ["..."]}.
  final Map<String, List<String>>? fields;

  factory ApiError.from(Object error) {
    if (error is ApiError) return error;
    if (error is DioException) {
      final response = error.response;
      if (response == null) return const ApiError(offline: true);
      return ApiError.fromBody(response.statusCode, response.data);
    }
    return const ApiError();
  }

  factory ApiError.fromBody(int? status, Object? body) {
    String? code;
    String? message;
    Map<String, List<String>>? fields;
    if (body is Map) {
      final detail = body['detail'];
      if (detail is String) message = detail;
      final rawCode = body['code'];
      if (rawCode is String) code = rawCode;
      fields = {};
      for (final entry in body.entries) {
        final value = entry.value;
        if (entry.key == 'detail' || entry.key == 'code') continue;
        if (value is List) {
          fields['${entry.key}'] = value.map((v) => '$v').toList();
        } else if (value is String) {
          fields['${entry.key}'] = [value];
        }
      }
      message ??= fields.values.expand((v) => v).firstOrNull;
    }
    return ApiError(
      status: status,
      code: code,
      message: message,
      fields: fields,
    );
  }

  @override
  String toString() => 'ApiError($status, $code, $message, offline: $offline)';
}
