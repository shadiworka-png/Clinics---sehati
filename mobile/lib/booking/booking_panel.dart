import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../api/api_error.dart';
import '../app/providers.dart';
import '../app/theme.dart';
import '../app/time_format.dart';
import '../auth/auth_controller.dart';
import '../cache/cached.dart';
import '../l10n/gen/app_localizations.dart';
import '../models/booking.dart';
import '../models/directory.dart';
import '../widgets/common.dart';
import '../widgets/error_banner.dart';
import 'booking_service.dart';

const bookingWindowDays = 14;

class BookingPanel extends ConsumerStatefulWidget {
  const BookingPanel(this.doctor, {super.key});

  final DoctorProfile doctor;

  @override
  ConsumerState<BookingPanel> createState() => _BookingPanelState();
}

class _BookingPanelState extends ConsumerState<BookingPanel> {
  bool _queue = false;
  int? _service;
  late DateTime _day = todayInAden();
  String? _slot;
  int? _patient;
  bool _busy = false;
  ApiError? _error;

  DoctorProfile get doctor => widget.doctor;

  bool get _queueOpen {
    final today = doctor.today;
    return today != null &&
        today.worksToday &&
        today.remoteQueue &&
        today.status == 'open';
  }

  String? _queueNote(AppLocalizations t) {
    final today = doctor.today;
    if (today == null || !today.worksToday) return t.notWorkingToday;
    if (!today.remoteQueue) return t.remoteQueueOff;
    if (today.status == 'paused') return t.queuePaused;
    if (today.status == 'closed') return t.queueClosed;
    return null;
  }

  Future<void> _book() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final appointment = await ref
          .read(bookingServiceProvider)
          .book(
            BookingRequest(
              doctorId: doctor.id,
              queue: _queue,
              date: isoDate(_queue ? todayInAden() : _day),
              slotStart: _slot,
              serviceId: _service,
              patientId: _patient,
            ),
          );
      if (mounted) await context.push('/appointments/${appointment.id}?new=1');
    } on ApiError catch (e) {
      if (mounted) setState(() => _error = e);
      ref.invalidate(slotsProvider);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  String _dayLabel(AppLocalizations t, DateTime day, int index) {
    if (index == 0) return t.today;
    if (index == 1) return t.tomorrow;
    return '${weekdayName(t, sehatiWeekday(day))} ${day.day}/${day.month}';
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final signedIn = ref.watch(authProvider) is SignedIn;
    final today = todayInAden();
    final days = [
      for (var i = 0; i < bookingWindowDays; i++) today.add(Duration(days: i)),
    ];
    final canSubmit = _queue ? _queueOpen : _slot != null;

    return Card(
      key: const Key('booking-panel'),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              t.bookTitle,
              style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 18),
            ),
            const SizedBox(height: 12),
            SegmentedButton<bool>(
              segments: [
                ButtonSegment(
                  value: false,
                  icon: const Icon(Icons.event),
                  label: Text(t.bookTime),
                ),
                ButtonSegment(
                  value: true,
                  icon: const Icon(Icons.groups),
                  label: Text(t.joinQueue),
                ),
              ],
              selected: {_queue},
              onSelectionChanged: (v) => setState(() {
                _queue = v.first;
                _error = null;
              }),
            ),
            if (doctor.services.isNotEmpty) ...[
              const SizedBox(height: 12),
              DropdownButtonFormField<int?>(
                key: const Key('service'),
                initialValue: _service,
                isExpanded: true,
                decoration: InputDecoration(
                  labelText: t.service,
                  isDense: true,
                ),
                items: [
                  DropdownMenuItem(value: null, child: Text(t.noService)),
                  for (final s in doctor.services)
                    DropdownMenuItem(
                      value: s.id,
                      child: Text('${s.name} · ${t.priceYer(s.priceYer)}'),
                    ),
                ],
                onChanged: (v) => setState(() {
                  _service = v;
                  _slot = null;
                }),
              ),
            ],
            const SizedBox(height: 12),
            if (_queue) ..._queueBody(t) else ..._slotBody(t, days),
            const SizedBox(height: 12),
            if (signedIn) ...[
              _ForWhom(
                value: _patient,
                onChanged: (v) => setState(() => _patient = v),
              ),
              const SizedBox(height: 12),
              if (_error != null) ...[
                ErrorBanner(
                  _error!.code == 'patient_profile_required'
                      ? t.profileRequired
                      : errorText(context, _error!),
                ),
                if (_error!.code == 'patient_profile_required')
                  TextButton.icon(
                    key: const Key('complete-profile'),
                    onPressed: () async {
                      await context.push('/account/profile');
                      if (mounted) setState(() => _error = null);
                    },
                    icon: const Icon(Icons.badge_outlined),
                    label: Text(t.completeProfile),
                  ),
                const SizedBox(height: 12),
              ],
              FilledButton(
                key: const Key('confirm-booking'),
                onPressed: _busy || !canSubmit ? null : _book,
                child: _busy
                    ? const SizedBox.square(
                        dimension: 22,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : Text(_queue ? t.confirmJoin : t.confirmBooking),
              ),
            ] else
              FilledButton.icon(
                key: const Key('login-to-book'),
                onPressed: () =>
                    context.push('/login?next=/doctors/${doctor.id}'),
                icon: const Icon(Icons.login),
                label: Text(t.loginToBook),
              ),
          ],
        ),
      ),
    );
  }

  List<Widget> _queueBody(AppLocalizations t) {
    final today = doctor.today;
    final note = _queueNote(t);
    return [
      if (today != null)
        IconLine(Icons.groups_outlined, t.queueNow(today.waiting)),
      if (today?.servingNumber != null)
        IconLine(Icons.campaign_outlined, t.servingNow(today!.servingNumber!)),
      if (note != null)
        Padding(
          padding: const EdgeInsets.only(top: 8),
          child: IconLine(Icons.info_outline, note, color: SehatiColors.warn),
        ),
    ];
  }

  List<Widget> _slotBody(AppLocalizations t, List<DateTime> days) {
    final path = apiPath('public/doctors/${doctor.id}/slots/', {
      'date': isoDate(_day),
      'service': _service?.toString(),
    });
    final slots = ref.watch(slotsProvider(path));
    return [
      Text(t.day, style: const TextStyle(fontWeight: FontWeight.w500)),
      const SizedBox(height: 6),
      SizedBox(
        height: 48,
        child: ListView.separated(
          scrollDirection: Axis.horizontal,
          itemCount: days.length,
          separatorBuilder: (_, _) => const SizedBox(width: 8),
          itemBuilder: (context, i) => ChoiceChip(
            key: Key('day-$i'),
            label: Text(_dayLabel(t, days[i], i)),
            selected: days[i] == _day,
            onSelected: (_) => setState(() {
              _day = days[i];
              _slot = null;
            }),
          ),
        ),
      ),
      const SizedBox(height: 12),
      Text(t.chooseSlot, style: const TextStyle(fontWeight: FontWeight.w500)),
      const SizedBox(height: 6),
      switch (slots) {
        AsyncData(:final value) when value.every((s) => !s.available) => Text(
          t.noSlots,
          style: const TextStyle(color: SehatiColors.inkMuted),
        ),
        AsyncData(:final value) => Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final s in value.where((s) => s.available))
              ChoiceChip(
                key: Key('slot-${s.start}'),
                label: Text(formatTime(s.start)),
                selected: _slot == s.start,
                onSelected: (_) => setState(() => _slot = s.start),
              ),
          ],
        ),
        AsyncError(:final error) => Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            ErrorBanner(errorText(context, error)),
            TextButton(
              onPressed: () => ref.invalidate(slotsProvider(path)),
              child: Text(t.retry),
            ),
          ],
        ),
        _ => const Padding(
          padding: EdgeInsets.all(8),
          child: Center(child: CircularProgressIndicator()),
        ),
      },
    ];
  }
}

class _ForWhom extends ConsumerWidget {
  const _ForWhom({required this.value, required this.onChanged});

  final int? value;
  final ValueChanged<int?> onChanged;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final family =
        ref.watch(bookablePatientsProvider).value ?? const <PatientRef>[];
    if (family.isEmpty) return const SizedBox.shrink();
    return DropdownButtonFormField<int?>(
      key: const Key('for-whom'),
      initialValue: value,
      isExpanded: true,
      decoration: InputDecoration(labelText: t.forWhom, isDense: true),
      items: [
        DropdownMenuItem(value: null, child: Text(t.self)),
        for (final p in family)
          DropdownMenuItem(
            value: p.id,
            child: Text(
              p.relationship.isEmpty
                  ? p.fullName
                  : '${p.fullName} (${p.relationship})',
            ),
          ),
      ],
      onChanged: onChanged,
    );
  }
}
