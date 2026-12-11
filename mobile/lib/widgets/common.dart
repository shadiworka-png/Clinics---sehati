import 'package:material_ui/material_ui.dart';

import '../app/theme.dart';
import '../l10n/gen/app_localizations.dart';

String weekdayName(AppLocalizations t, int day) => switch (day) {
  0 => t.weekday0,
  1 => t.weekday1,
  2 => t.weekday2,
  3 => t.weekday3,
  4 => t.weekday4,
  5 => t.weekday5,
  _ => t.weekday6,
};

String kindName(AppLocalizations t, String kind) => switch (kind) {
  'lab' => t.kindLab,
  'pharmacy' => t.kindPharmacy,
  _ => t.kindClinic,
};

/// A titled card section, as on the web pages.
class Section extends StatelessWidget {
  const Section({super.key, required this.title, required this.children});

  final String title;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              title,
              style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 17),
            ),
            const SizedBox(height: 8),
            ...children,
          ],
        ),
      ),
    );
  }
}

/// Icon next to text (SPEC: icons next to text for low-literacy users).
class IconLine extends StatelessWidget {
  const IconLine(
    this.icon,
    this.text, {
    super.key,
    this.color = SehatiColors.inkMuted,
  });

  final IconData icon;
  final String text;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 2),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsets.only(top: 3),
            child: Icon(icon, size: 18, color: color),
          ),
          const SizedBox(width: 6),
          Expanded(
            child: Text(text, style: TextStyle(color: color)),
          ),
        ],
      ),
    );
  }
}
