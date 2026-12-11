import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../app/theme.dart';
import '../booking/booking_panel.dart';
import '../l10n/gen/app_localizations.dart';
import '../models/directory.dart';
import '../widgets/cached_view.dart';
import '../widgets/common.dart';

class DoctorScreen extends StatelessWidget {
  const DoctorScreen({super.key, required this.id});

  final int id;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(),
      body: CachedView(
        path: 'public/doctors/$id/',
        builder: (context, data) {
          final doctor = DoctorProfile.fromJson(data! as Map<String, dynamic>);
          return DoctorDetails(doctor, booking: BookingPanel(doctor));
        },
      ),
    );
  }
}

class DoctorDetails extends StatelessWidget {
  const DoctorDetails(this.doctor, {super.key, this.booking});

  final DoctorProfile doctor;

  /// The booking panel (added by the booking step).
  final Widget? booking;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final facility = doctor.facility;
    final today = doctor.today;
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Text(
          doctor.fullName,
          style: Theme.of(context).textTheme.headlineSmall
              ?.copyWith(fontWeight: FontWeight.w700),
        ),
        if (doctor.specialties.isNotEmpty)
          Text(
            doctor.specialtyText,
            style: const TextStyle(color: SehatiColors.brand700, fontSize: 17),
          ),
        const SizedBox(height: 12),
        if (today != null) ...[_TodayLine(today), const SizedBox(height: 12)],
        if (booking != null) ...[booking!, const SizedBox(height: 12)],
        if (facility != null) ...[
          Section(
            title: t.doctorFacility,
            children: [
              InkWell(
                onTap: () => context.push('/clinics/${facility.id}'),
                child: IconLine(
                  Icons.local_hospital_outlined,
                  facility.name,
                  color: SehatiColors.brand700,
                ),
              ),
              IconLine(
                Icons.place_outlined,
                [
                  facility.districtName,
                  facility.address,
                ].where((s) => s.isNotEmpty).join(' · '),
              ),
              if (facility.landmark.isNotEmpty)
                IconLine(Icons.flag_outlined, t.landmark(facility.landmark)),
              if (doctor.facilityPhone.isNotEmpty)
                Directionality(
                  textDirection: TextDirection.ltr,
                  child: IconLine(Icons.phone_outlined, doctor.facilityPhone),
                ),
            ],
          ),
          const SizedBox(height: 12),
        ],
        if (doctor.bio.isNotEmpty) ...[
          Section(title: t.doctorAbout, children: [Text(doctor.bio)]),
          const SizedBox(height: 12),
        ],
        if (doctor.hours.isNotEmpty) ...[
          Section(
            title: t.doctorHours,
            children: [
              for (final h in doctor.hours)
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 3),
                  child: Row(
                    children: [
                      Expanded(child: Text(weekdayName(t, h.weekday))),
                      Text(
                        '${h.start}–${h.end}',
                        textDirection: TextDirection.ltr,
                      ),
                    ],
                  ),
                ),
            ],
          ),
          const SizedBox(height: 12),
        ],
        if (doctor.services.isNotEmpty) ServicesSection(doctor.services),
      ],
    );
  }
}

class _TodayLine extends StatelessWidget {
  const _TodayLine(this.today);

  final TodayQueue today;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    if (!today.worksToday) return IconLine(Icons.event_busy, t.notWorkingToday);
    return Wrap(
      spacing: 16,
      children: [
        IconLine(
          Icons.groups_outlined,
          t.queueNow(today.waiting),
          color: SehatiColors.ok,
        ),
        if (today.servingNumber != null)
          IconLine(
            Icons.campaign_outlined,
            t.servingNow(today.servingNumber!),
            color: SehatiColors.ok,
          ),
      ],
    );
  }
}

class ServicesSection extends StatelessWidget {
  const ServicesSection(this.services, {super.key});

  final List<Service> services;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    return Section(
      title: t.doctorServices,
      children: [
        for (final s in services)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 4),
            child: Row(
              children: [
                Expanded(child: Text(s.name)),
                Text(
                  '${t.priceYer(s.priceYer)} · ${t.minutes(s.minutes)}',
                  style: const TextStyle(color: SehatiColors.inkMuted),
                ),
              ],
            ),
          ),
      ],
    );
  }
}
