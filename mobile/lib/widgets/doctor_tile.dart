import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../app/theme.dart';
import '../l10n/gen/app_localizations.dart';
import '../models/directory.dart';
import 'common.dart';

class DoctorTile extends StatelessWidget {
  const DoctorTile(this.doctor, {super.key});

  final DoctorCard doctor;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final facility = doctor.facility;
    final today = doctor.worksOn(DateTime.now());
    return Card(
      key: const Key('doctor-card'),
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: () => context.push('/doctors/${doctor.id}'),
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                doctor.fullName,
                style: const TextStyle(
                  fontWeight: FontWeight.w700,
                  fontSize: 17,
                ),
              ),
              if (doctor.specialties.isNotEmpty)
                Text(
                  doctor.specialtyText,
                  style: const TextStyle(color: SehatiColors.brand700),
                ),
              const SizedBox(height: 4),
              if (facility != null) ...[
                IconLine(Icons.local_hospital_outlined, facility.name),
                IconLine(Icons.place_outlined, facility.districtName),
              ],
              if (today)
                IconLine(Icons.schedule, t.worksToday, color: SehatiColors.ok),
            ],
          ),
        ),
      ),
    );
  }
}

class FacilityTile extends StatelessWidget {
  const FacilityTile(this.facility, {super.key});

  final FacilityBrief facility;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    return Card(
      key: const Key('facility-card'),
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: () => context.push('/clinics/${facility.id}'),
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                facility.name,
                style: const TextStyle(
                  fontWeight: FontWeight.w700,
                  fontSize: 17,
                ),
              ),
              Text(
                kindName(t, facility.kind),
                style: const TextStyle(color: SehatiColors.brand700),
              ),
              const SizedBox(height: 4),
              IconLine(
                Icons.place_outlined,
                [
                  facility.districtName,
                  facility.address,
                ].where((s) => s.isNotEmpty).join(' · '),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
