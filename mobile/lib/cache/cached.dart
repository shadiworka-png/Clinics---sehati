import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/api_error.dart';
import '../app/providers.dart';

/// Data for a screen: possibly from the phone's cache while a fresh copy loads.
class Fetched<T> {
  const Fetched(
    this.data, {
    this.cachedAt,
    this.refreshing = false,
    this.error,
  });

  final T data;

  /// Set when [data] came from the cache (not yet confirmed by the server).
  final DateTime? cachedAt;
  final bool refreshing;

  /// The last refresh failed (e.g. offline); [data] is the cached copy.
  final ApiError? error;

  bool get fromCache => cachedAt != null;
}

/// GET [path] with "stale while revalidate": show the cached answer at once, then replace it
/// with the server's. Without a cached copy, errors surface normally.
class CachedJson extends AsyncNotifier<Fetched<Object?>> {
  CachedJson(this.path);

  /// API path including the query string, e.g. `search/doctors/?q=x`.
  final String path;

  @override
  Future<Fetched<Object?>> build() async {
    final cache = ref.read(cacheStoreProvider);
    final cached = await cache.read(path);
    if (cached != null) {
      unawaited(Future.microtask(refresh));
      return Fetched(cached.data, cachedAt: cached.savedAt, refreshing: true);
    }
    final fresh = await ref.read(apiClientProvider).getAny(path);
    await cache.write(path, fresh);
    return Fetched(fresh);
  }

  /// Fetch again from the server; on failure keep what is shown and record the error.
  Future<void> refresh() async {
    final current = state.value;
    if (current != null && !current.refreshing) {
      state = AsyncData(
        Fetched(current.data, cachedAt: current.cachedAt, refreshing: true),
      );
    }
    try {
      final fresh = await ref.read(apiClientProvider).getAny(path);
      await ref.read(cacheStoreProvider).write(path, fresh);
      if (ref.mounted) state = AsyncData(Fetched(fresh));
    } on ApiError catch (e) {
      if (!ref.mounted) return;
      final shown = state.value;
      if (shown == null) {
        state = AsyncError(e, StackTrace.current);
      } else {
        state = AsyncData(
          Fetched(shown.data, cachedAt: shown.cachedAt, error: e),
        );
      }
    }
  }
}

final cachedJsonProvider = AsyncNotifierProvider.autoDispose
    .family<CachedJson, Fetched<Object?>, String>(CachedJson.new);

/// Builds `path?query` with stable parameter order, so equal searches share a cache entry.
String apiPath(String path, [Map<String, String?> query = const {}]) {
  final params = {
    for (final key in query.keys.toList()..sort())
      if (query[key] != null && query[key]!.isNotEmpty) key: query[key]!,
  };
  return params.isEmpty ? path : '$path?${Uri(queryParameters: params).query}';
}
