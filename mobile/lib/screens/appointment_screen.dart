import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../api/api_error.dart';
import '../app/theme.dart';
import '../booking/booking_service.dart';
import '../cache/cached.dart';
import '../l10n/gen/app_localizations.dart';
import '../live/live_card.dart';
import '../models/booking.dart';
import '../widgets/cached_view.dart';
import '../widgets/common.dart';
import '../widgets/error_banner.dart';
import 'appointments_screen.dart';

class AppointmentScreen extends ConsumerStatefulWidget {
  const AppointmentScreen({
    super.key,
    required this.id,
    this.justBooked = false,
  });

  final int id;
  final bool justBooked;

  @override
  ConsumerState<AppointmentScreen> createState() => _AppointmentScreenState();
}

class _AppointmentScreenState extends ConsumerState<AppointmentScreen> {
  bool _busy = false;
  String? _error;

  String get _path => 'appointments/${widget.id}/';

  Future<void> _cancel() async {
    final t = AppLocalizations.of(context);
    final sure = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        content: Text(t.cancelConfirm),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: Text(t.cancelNo),
          ),
          TextButton(
            key: const Key('cancel-yes'),
            onPressed: () => Navigator.pop(context, true),
            child: Text(
              t.cancelYes,
              style: const TextStyle(color: SehatiColors.danger),
            ),
          ),
        ],
      ),
    );
    if (sure != true) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await ref.read(bookingServiceProvider).cancel(widget.id);
      ref.invalidate(cachedJsonProvider(_path));
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(t.cancelled)));
      }
    } on ApiError catch (e) {
      if (mounted) setState(() => _error = errorText(context, e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    return Scaffold(
      appBar: AppBar(),
      body: CachedView(
        path: _path,
        builder: (context, data) {
          final a = Appointment.fromJson(data! as Map<String, dynamic>);
          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              if (widget.justBooked && a.isActive) ...[
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: SehatiColors.brand50,
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: IconLine(
                    Icons.check_circle,
                    t.booked,
                    color: SehatiColors.ok,
                  ),
                ),
                const SizedBox(height: 12),
              ],
              Text(
                a.doctorName,
                style: Theme.of(context).textTheme.headlineSmall
                    ?.copyWith(fontWeight: FontWeight.w700),
              ),
              Text(
                statusName(t, a.status),
                key: const Key('appointment-status'),
                style: TextStyle(
                  color: statusColor(a.status),
                  fontWeight: FontWeight.w700,
                ),
              ),
              const SizedBox(height: 12),
              if (a.isToday && a.isActive) ...[
                LiveCard(
                  appointmentId: a.id,
                  onStatusChanged: () {
                    ref.invalidate(cachedJsonProvider(_path));
                    ref.invalidate(cachedJsonProvider(upcomingPath));
                  },
                ),
                const SizedBox(height: 12),
              ],
              Section(
                title: a.kind == 'queue' ? t.kindQueue : t.kindScheduled,
                children: [
                  IconLine(Icons.event, whenText(t, a)),
                  IconLine(Icons.local_hospital_outlined, a.facilityName),
                  if (a.facilityAddress.isNotEmpty)
                    IconLine(Icons.place_outlined, a.facilityAddress),
                  IconLine(
                    Icons.person_outline,
                    t.forPatient(a.patient.fullName),
                  ),
                  if (a.serviceName != null)
                    IconLine(
                      Icons.medical_services_outlined,
                      a.priceYer == null
                          ? a.serviceName!
                          : '${a.serviceName} · ${t.priceYer(a.priceYer!)}',
                    ),
                ],
              ),
              const SizedBox(height: 12),
              if (_error != null) ...[
                ErrorBanner(_error!),
                const SizedBox(height: 12),
              ],
              if (a.canCancel) ...[
                OutlinedButton.icon(
                  key: const Key('cancel-booking'),
                  onPressed: _busy ? null : _cancel,
                  style: OutlinedButton.styleFrom(
                    foregroundColor: SehatiColors.danger,
                  ),
                  icon: const Icon(Icons.event_busy),
                  label: Text(t.cancelBooking),
                ),
                const SizedBox(height: 4),
                Text(
                  t.cancelHint,
                  style: const TextStyle(
                    color: SehatiColors.inkMuted,
                    fontSize: 14,
                  ),
                ),
              ],
            ],
          );
        },
      ),
    );
  }
}
