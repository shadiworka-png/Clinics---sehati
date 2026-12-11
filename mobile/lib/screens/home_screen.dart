import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../app/providers.dart';
import '../app/theme.dart';
import '../auth/auth_controller.dart';
import '../booking/booking_service.dart';
import '../cache/cached.dart';
import '../l10n/gen/app_localizations.dart';
import '../models/booking.dart';
import '../models/directory.dart';
import 'appointments_screen.dart';

class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final auth = ref.watch(authProvider);
    final specialtiesData = ref
        .watch(cachedJsonProvider('specialties/'))
        .value
        ?.data;
    final specialties = specialtiesData is List
        ? specialtiesData
              .cast<Map<String, dynamic>>()
              .map(Named.fromJson)
              .toList()
        : const <Named>[];
    return Scaffold(
      appBar: AppBar(
        title: Row(
          children: [
            const Icon(Icons.favorite_border, color: SehatiColors.brand600),
            const SizedBox(width: 8),
            Text(
              t.appName,
              style: const TextStyle(fontWeight: FontWeight.w700),
            ),
          ],
        ),
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Text(
            auth is SignedIn && auth.me.fullName.isNotEmpty
                ? t.homeGreeting(auth.me.fullName)
                : t.homeTitle,
            style: Theme.of(context).textTheme.headlineSmall
                ?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 8),
          Text(
            t.homeBody,
            style: const TextStyle(color: SehatiColors.inkMuted),
          ),
          if (auth is SignedIn) const _NextAppointment(),
          const SizedBox(height: 16),
          TextField(
            key: const Key('home-search'),
            readOnly: true,
            onTap: () => context.push('/search'),
            decoration: InputDecoration(
              hintText: t.searchHint,
              prefixIcon: const Icon(Icons.search),
            ),
          ),
          if (specialties.isNotEmpty) ...[
            const SizedBox(height: 16),
            Text(
              t.specialtiesTitle,
              style: const TextStyle(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                for (final s in specialties.take(12))
                  ActionChip(
                    label: Text(s.name),
                    onPressed: () => context.push('/search?specialty=${s.id}'),
                  ),
              ],
            ),
          ],
          if (auth is SignedOut) ...[
            const SizedBox(height: 24),
            FilledButton.icon(
              key: const Key('login'),
              onPressed: () => context.push('/login'),
              icon: const Icon(Icons.login),
              label: Text(t.loginButton),
            ),
          ],
        ],
      ),
    );
  }
}

/// The soonest active booking, so today's patient reaches the live page in one tap.
class _NextAppointment extends ConsumerWidget {
  const _NextAppointment();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final data = ref.watch(cachedJsonProvider(upcomingPath)).value?.data;
    final rows = data is Map ? data['results'] : null;
    if (rows is! List) return const SizedBox.shrink();
    final next = rows
        .cast<Map<String, dynamic>>()
        .map(Appointment.fromJson)
        .where((a) => a.isActive)
        .firstOrNull;
    if (next == null) return const SizedBox.shrink();
    return Padding(
      key: const Key('next-appointment'),
      padding: const EdgeInsets.only(top: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            t.nextAppointment,
            style: const TextStyle(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 8),
          AppointmentCard(next),
        ],
      ),
    );
  }
}
