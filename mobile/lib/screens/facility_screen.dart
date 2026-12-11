import 'package:material_ui/material_ui.dart';

import '../app/theme.dart';
import '../l10n/gen/app_localizations.dart';
import '../models/directory.dart';
import '../widgets/cached_view.dart';
import '../widgets/common.dart';
import '../widgets/doctor_tile.dart';
import 'doctor_screen.dart';

class FacilityScreen extends StatelessWidget {
  const FacilityScreen({super.key, required this.id});

  final int id;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    return Scaffold(
      appBar: AppBar(),
      body: CachedView(
        path: 'public/facilities/$id/',
        builder: (context, data) {
          final facility = FacilityProfile.fromJson(
            data! as Map<String, dynamic>,
          );
          final brief = facility.brief;
          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              Text(
                brief.name,
                style: Theme.of(context).textTheme.headlineSmall
                    ?.copyWith(fontWeight: FontWeight.w700),
              ),
              Text(
                kindName(t, brief.kind),
                style: const TextStyle(color: SehatiColors.brand700),
              ),
              const SizedBox(height: 8),
              IconLine(
                Icons.place_outlined,
                [
                  brief.districtName,
                  brief.address,
                ].where((s) => s.isNotEmpty).join(' · '),
              ),
              if (brief.landmark.isNotEmpty)
                IconLine(Icons.flag_outlined, t.landmark(brief.landmark)),
              if (facility.phone.isNotEmpty)
                Directionality(
                  textDirection: TextDirection.ltr,
                  child: IconLine(Icons.phone_outlined, facility.phone),
                ),
              if (facility.description.isNotEmpty) ...[
                const SizedBox(height: 8),
                Text(facility.description),
              ],
              const SizedBox(height: 16),
              Text(
                t.facilityDoctors,
                style: const TextStyle(
                  fontWeight: FontWeight.w700,
                  fontSize: 17,
                ),
              ),
              const SizedBox(height: 8),
              for (final doctor in facility.doctors) ...[
                DoctorTile(doctor),
                const SizedBox(height: 10),
              ],
              if (facility.services.isNotEmpty)
                ServicesSection(facility.services),
            ],
          );
        },
      ),
    );
  }
}
