import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../app/theme.dart';
import '../app/time_format.dart';
import '../booking/booking_service.dart';
import '../l10n/gen/app_localizations.dart';
import '../models/booking.dart';
import '../widgets/cached_view.dart';
import '../widgets/common.dart';

String statusName(AppLocalizations t, String status) => switch (status) {
  'checked_in' => t.statusCheckedIn,
  'called' => t.statusCalled,
  'in_consultation' => t.statusInConsultation,
  'done' => t.statusDone,
  'cancelled' => t.statusCancelled,
  'no_show' => t.statusNoShow,
  _ => t.statusBooked,
};

Color statusColor(String status) => switch (status) {
  'cancelled' || 'no_show' => SehatiColors.danger,
  'done' => SehatiColors.inkMuted,
  'called' || 'in_consultation' => SehatiColors.ok,
  _ => SehatiColors.brand700,
};

String whenText(AppLocalizations t, Appointment a) {
  final date = DateTime.parse(a.date);
  final day =
      '${weekdayName(t, (date.weekday + 1) % 7)} ${date.day}/${date.month}';
  if (a.kind == 'queue') {
    return a.queueNumber == null
        ? '$day · ${t.kindQueue}'
        : '$day · ${t.yourNumber(a.queueNumber!)}';
  }
  return '$day · ${t.atTime(formatTime(a.slotStart))}';
}

class AppointmentsScreen extends ConsumerWidget {
  const AppointmentsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    return DefaultTabController(
      length: 2,
      child: Scaffold(
        appBar: AppBar(
          title: Text(t.appointmentsTitle),
          bottom: TabBar(
            tabs: [
              Tab(text: t.upcoming),
              Tab(text: t.past),
            ],
          ),
        ),
        body: TabBarView(
          children: [
            _List(path: upcomingPath),
            _List(path: pastPath),
          ],
        ),
      ),
    );
  }
}

class _List extends StatelessWidget {
  const _List({required this.path});

  final String path;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    return CachedView(
      path: path,
      builder: (context, data) {
        final rows = ((data! as Map<String, dynamic>)['results'] as List)
            .cast<Map<String, dynamic>>()
            .map(Appointment.fromJson)
            .toList();
        if (rows.isEmpty) {
          return ListView(
            padding: const EdgeInsets.all(24),
            children: [
              Text(t.noAppointments, textAlign: TextAlign.center),
              const SizedBox(height: 12),
              OutlinedButton.icon(
                onPressed: () => context.push('/search'),
                icon: const Icon(Icons.search),
                label: Text(t.findDoctor),
              ),
            ],
          );
        }
        return ListView.separated(
          padding: const EdgeInsets.all(16),
          itemCount: rows.length,
          separatorBuilder: (_, _) => const SizedBox(height: 10),
          itemBuilder: (context, i) => AppointmentCard(rows[i]),
        );
      },
    );
  }
}

class AppointmentCard extends StatelessWidget {
  const AppointmentCard(this.appointment, {super.key});

  final Appointment appointment;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final a = appointment;
    return Card(
      key: Key('appointment-${a.id}'),
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: () => context.push('/appointments/${a.id}'),
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      a.doctorName,
                      style: const TextStyle(
                        fontWeight: FontWeight.w700,
                        fontSize: 17,
                      ),
                    ),
                  ),
                  Text(
                    statusName(t, a.status),
                    style: TextStyle(
                      color: statusColor(a.status),
                      fontWeight: FontWeight.w500,
                    ),
                  ),
                ],
              ),
              IconLine(Icons.event, whenText(t, a)),
              IconLine(Icons.local_hospital_outlined, a.facilityName),
              IconLine(Icons.person_outline, t.forPatient(a.patient.fullName)),
            ],
          ),
        ),
      ),
    );
  }
}
