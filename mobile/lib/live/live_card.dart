import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../app/theme.dart';
import '../l10n/gen/app_localizations.dart';
import 'live_position.dart';

String liveHeadline(AppLocalizations t, Position p) => switch (p.status) {
  'called' => t.liveYourTurn,
  'in_consultation' => t.liveWithDoctor,
  'done' => t.liveFinished,
  'cancelled' => t.liveCancelled,
  'no_show' => t.liveNoShow,
  _ when p.ahead == null => t.liveNotInLine,
  _ when p.ahead == 0 => t.liveNext,
  _ => t.liveAhead(p.ahead!),
};

/// The big "where am I in the line" card, as on the web.
class LiveCard extends ConsumerWidget {
  const LiveCard({
    super.key,
    required this.appointmentId,
    this.onStatusChanged,
  });

  final int appointmentId;

  /// Called when the visit's status changes (e.g. called, done), to refresh the page.
  final VoidCallback? onStatusChanged;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    ref.listen(livePositionProvider(appointmentId), (previous, next) {
      final before = previous?.position?.status;
      final now = next.position?.status;
      if (before != null && now != null && before != now) {
        if (now == 'called') HapticFeedback.heavyImpact();
        onStatusChanged?.call();
      }
    });
    final live = ref.watch(livePositionProvider(appointmentId));
    final p = live.position;
    if (p == null) {
      return const Card(
        child: Padding(
          padding: EdgeInsets.all(24),
          child: Center(child: CircularProgressIndicator()),
        ),
      );
    }
    final called = p.status == 'called';
    final number = TextStyle(
      fontSize: 44,
      fontWeight: FontWeight.w700,
      color: called ? SehatiColors.brand700 : SehatiColors.ink,
    );
    return Semantics(
      liveRegion: true,
      child: Card(
        key: const Key('live-card'),
        color: called ? SehatiColors.brand50 : null,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(14),
          side: BorderSide(
            color: called ? SehatiColors.brand600 : SehatiColors.line,
            width: called ? 2 : 1,
          ),
        ),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            children: [
              Text(
                t.liveTitle,
                style: const TextStyle(color: SehatiColors.inkMuted),
              ),
              const SizedBox(height: 8),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                children: [
                  Column(
                    children: [
                      Text(
                        t.liveYourNumber,
                        style: const TextStyle(color: SehatiColors.inkMuted),
                      ),
                      Text(
                        '${p.queueNumber ?? '–'}',
                        key: const Key('my-number'),
                        style: number.copyWith(color: SehatiColors.brand700),
                      ),
                    ],
                  ),
                  Column(
                    children: [
                      Text(
                        t.liveServing,
                        style: const TextStyle(color: SehatiColors.inkMuted),
                      ),
                      Text(
                        '${p.servingNumber ?? '–'}',
                        key: const Key('serving-number'),
                        style: number,
                      ),
                    ],
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Text(
                liveHeadline(t, p),
                key: const Key('live-headline'),
                textAlign: TextAlign.center,
                style: const TextStyle(
                  fontSize: 20,
                  fontWeight: FontWeight.w700,
                ),
              ),
              if (p.waitMin != null && p.waitMax != null && p.waitMax! > 0) ...[
                const SizedBox(height: 6),
                Text(
                  t.liveWait(p.waitMin!, p.waitMax!),
                  textAlign: TextAlign.center,
                ),
                Text(
                  t.liveEstimateNote,
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                    fontSize: 13,
                    color: SehatiColors.inkMuted,
                  ),
                ),
              ],
              if (p.queueStatus == 'paused') ...[
                const SizedBox(height: 6),
                Text(
                  t.livePaused,
                  style: const TextStyle(color: SehatiColors.warn),
                ),
              ],
              if (p.queueStatus == 'closed') ...[
                const SizedBox(height: 6),
                Text(
                  t.liveClosed,
                  style: const TextStyle(color: SehatiColors.inkMuted),
                ),
              ],
              const SizedBox(height: 8),
              Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  Icon(
                    live.mode == LiveMode.live ? Icons.bolt : Icons.sync,
                    size: 14,
                    color: SehatiColors.inkMuted,
                  ),
                  const SizedBox(width: 4),
                  Text(
                    live.mode == LiveMode.live
                        ? t.liveModeLive
                        : t.liveModePolling,
                    key: const Key('live-mode'),
                    style: const TextStyle(
                      fontSize: 12,
                      color: SehatiColors.inkMuted,
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
