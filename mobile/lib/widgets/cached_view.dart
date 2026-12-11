import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../app/theme.dart';
import '../cache/cached.dart';
import '../l10n/gen/app_localizations.dart';
import 'error_banner.dart';

/// Shows a cached API resource: a spinner on first load, the data (with a "from cache"
/// note when the server could not confirm it), or an error with a retry button.
class CachedView extends ConsumerWidget {
  const CachedView({super.key, required this.path, required this.builder});

  final String path;
  final Widget Function(BuildContext context, Object? data) builder;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final provider = cachedJsonProvider(path);
    final state = ref.watch(provider);
    return switch (state) {
      AsyncData(:final value) => RefreshIndicator(
        onRefresh: () => ref.read(provider.notifier).refresh(),
        child: Column(
          children: [
            if (value.error != null || (value.fromCache && !value.refreshing))
              StaleNote(value),
            Expanded(child: builder(context, value.data)),
          ],
        ),
      ),
      AsyncError(:final error) => Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              ErrorBanner(errorText(context, error)),
              const SizedBox(height: 12),
              OutlinedButton.icon(
                onPressed: () => ref.invalidate(provider),
                icon: const Icon(Icons.refresh),
                label: Text(AppLocalizations.of(context).retry),
              ),
            ],
          ),
        ),
      ),
      _ => const Center(child: CircularProgressIndicator()),
    };
  }
}

class StaleNote extends StatelessWidget {
  const StaleNote(this.value, {super.key});

  final Fetched<Object?> value;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final offline = value.error?.offline ?? false;
    final at = value.cachedAt;
    final minutes = at == null ? 0 : DateTime.now().difference(at).inMinutes;
    final text = offline
        ? t.cachedOffline
        : minutes < 1
        ? t.cachedJustNow
        : t.cachedAgo(minutes);
    return Container(
      key: const Key('stale-note'),
      width: double.infinity,
      color: const Color(0xFFFFFBEB),
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      child: Row(
        children: [
          Icon(
            offline ? Icons.cloud_off : Icons.history,
            size: 18,
            color: SehatiColors.warn,
          ),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              offline && at != null && minutes >= 1
                  ? '$text ${t.cachedAgo(minutes)}'
                  : text,
              style: const TextStyle(color: SehatiColors.warn, fontSize: 14),
            ),
          ),
        ],
      ),
    );
  }
}
