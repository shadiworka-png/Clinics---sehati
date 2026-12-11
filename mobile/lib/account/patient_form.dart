import 'package:material_ui/material_ui.dart';

import '../api/api_error.dart';
import '../models/booking.dart';
import '../models/patient.dart';
import '../l10n/gen/app_localizations.dart';
import '../widgets/error_banner.dart';

/// Parses `YYYY-MM-DD` (also with `/`), as typed on the phone keyboard.
DateTime? parseBirthDate(String text) {
  final match = RegExp(r'^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$')
      .firstMatch(text.trim());
  if (match == null) return null;
  final year = int.parse(match[1]!);
  final month = int.parse(match[2]!);
  final day = int.parse(match[3]!);
  final date = DateTime(year, month, day);
  // DateTime rolls 2015-02-31 over to March: reject such dates.
  if (date.year != year || date.month != month || date.day != day) return null;
  return date;
}

/// Name, birth date and sex, plus relationship for family members.
class PatientForm extends StatefulWidget {
  const PatientForm({
    super.key,
    required this.onSave,
    this.initial,
    this.withRelationship = false,
  });

  final Patient? initial;
  final bool withRelationship;

  /// Throws [ApiError] when the server refuses; field errors show under the fields.
  final Future<void> Function(PatientInput input) onSave;

  @override
  State<PatientForm> createState() => _PatientFormState();
}

class _PatientFormState extends State<PatientForm> {
  final _form = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.initial?.fullName);
  late final _birth = TextEditingController(
    text: widget.initial == null ? '' : isoDate(widget.initial!.dateOfBirth),
  );
  late final _relationship = TextEditingController(
    text: widget.initial?.relationship,
  );
  late String? _sex = widget.initial?.sex;
  bool _sexMissing = false;
  bool _busy = false;
  ApiError? _error;

  @override
  void dispose() {
    _name.dispose();
    _birth.dispose();
    _relationship.dispose();
    super.dispose();
  }

  String? _fieldError(String field) => _error?.fields?[field]?.join('\n');

  Future<void> _pickDate() async {
    final now = nowInAden();
    final picked = await showDatePicker(
      context: context,
      initialDate: parseBirthDate(_birth.text) ?? DateTime(now.year - 30),
      firstDate: DateTime(1900),
      lastDate: DateTime(now.year, now.month, now.day),
      initialDatePickerMode: DatePickerMode.year,
    );
    if (picked != null) setState(() => _birth.text = isoDate(picked));
  }

  Future<void> _save() async {
    setState(() {
      _error = null;
      _sexMissing = _sex == null;
    });
    final valid = _form.currentState!.validate();
    if (!valid || _sex == null) return;
    setState(() => _busy = true);
    try {
      await widget.onSave(
        PatientInput(
          fullName: _name.text,
          dateOfBirth: parseBirthDate(_birth.text)!,
          sex: _sex!,
          relationship: widget.withRelationship ? _relationship.text : null,
        ),
      );
    } on ApiError catch (e) {
      if (mounted) setState(() => _error = e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final fieldErrors = {...?_error?.fields?.keys};
    final general =
        _error != null &&
        (fieldErrors.isEmpty ||
            fieldErrors.difference({
              'full_name',
              'date_of_birth',
              'sex',
              'relationship',
            }).isNotEmpty);
    return Form(
      key: _form,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          TextFormField(
            key: const Key('patient-name'),
            controller: _name,
            textInputAction: TextInputAction.next,
            decoration: InputDecoration(
              labelText: t.nameLabel,
              errorText: _fieldError('full_name'),
            ),
            validator: (v) =>
                (v ?? '').trim().length < 3 ? t.nameRequired : null,
          ),
          const SizedBox(height: 12),
          TextFormField(
            key: const Key('patient-birth'),
            controller: _birth,
            keyboardType: TextInputType.datetime,
            textDirection: TextDirection.ltr,
            decoration: InputDecoration(
              labelText: t.birthDateLabel,
              hintText: t.birthDateHint,
              errorText: _fieldError('date_of_birth'),
              suffixIcon: IconButton(
                key: const Key('pick-date'),
                tooltip: t.pickDate,
                icon: const Icon(Icons.calendar_month),
                onPressed: _pickDate,
              ),
            ),
            validator: (v) {
              final date = parseBirthDate(v ?? '');
              if (date == null) return t.birthDateInvalid;
              if (date.isAfter(nowInAden())) return t.birthDateFuture;
              return null;
            },
          ),
          const SizedBox(height: 12),
          Text(t.sexLabel),
          const SizedBox(height: 6),
          SegmentedButton<String>(
            key: const Key('patient-sex'),
            emptySelectionAllowed: true,
            segments: [
              ButtonSegment(
                value: 'male',
                label: Text(t.sexMale, key: const Key('sex-male')),
              ),
              ButtonSegment(
                value: 'female',
                label: Text(t.sexFemale, key: const Key('sex-female')),
              ),
            ],
            selected: {?_sex},
            onSelectionChanged: (s) => setState(() {
              _sex = s.firstOrNull;
              _sexMissing = false;
            }),
          ),
          if (_sexMissing || _fieldError('sex') != null)
            Padding(
              padding: const EdgeInsets.only(top: 6),
              child: Text(
                _fieldError('sex') ?? t.sexRequired,
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            ),
          if (widget.withRelationship) ...[
            const SizedBox(height: 12),
            TextFormField(
              key: const Key('patient-relationship'),
              controller: _relationship,
              decoration: InputDecoration(
                labelText: t.relationshipLabel,
                hintText: t.relationshipHint,
                errorText: _fieldError('relationship'),
              ),
            ),
          ],
          const SizedBox(height: 16),
          if (general) ...[
            ErrorBanner(errorText(context, _error!)),
            const SizedBox(height: 12),
          ],
          FilledButton(
            key: const Key('patient-save'),
            onPressed: _busy ? null : _save,
            child: _busy
                ? const SizedBox.square(
                    dimension: 22,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : Text(t.saveButton),
          ),
        ],
      ),
    );
  }
}
