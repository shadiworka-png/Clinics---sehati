import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../account/account_service.dart';
import '../account/patient_form.dart';
import '../l10n/gen/app_localizations.dart';
import '../models/patient.dart';
import '../widgets/error_banner.dart';
import 'profile_screen.dart';

/// Family members the account books for.
class FamilyScreen extends ConsumerWidget {
  const FamilyScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final family = ref.watch(familyProvider);
    return Scaffold(
      appBar: AppBar(title: Text(t.familyTitle)),
      floatingActionButton: FloatingActionButton.extended(
        key: const Key('add-family'),
        onPressed: () => context.push('/account/family/new'),
        icon: const Icon(Icons.person_add_alt),
        label: Text(t.addFamilyMember),
      ),
      body: switch (family) {
        AsyncData(:final value) when value.isEmpty => ListView(
          padding: const EdgeInsets.all(24),
          children: [Text(t.familyEmpty, textAlign: TextAlign.center)],
        ),
        AsyncData(:final value) => ListView.separated(
          padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
          itemCount: value.length,
          separatorBuilder: (_, _) => const SizedBox(height: 8),
          itemBuilder: (context, i) => _MemberTile(value[i]),
        ),
        AsyncError(:final error) => ListView(
          padding: const EdgeInsets.all(16),
          children: [
            ErrorBanner(errorText(context, error)),
            TextButton(
              onPressed: () => ref.invalidate(familyProvider),
              child: Text(t.retry),
            ),
          ],
        ),
        _ => const Center(child: CircularProgressIndicator()),
      },
    );
  }
}

class _MemberTile extends StatelessWidget {
  const _MemberTile(this.member);

  final Patient member;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final details = [
      if (member.relationship.isNotEmpty) member.relationship,
      member.sex == 'female' ? t.sexFemale : t.sexMale,
      t.ageYears(member.ageOn()),
    ].join(' · ');
    return Card(
      child: ListTile(
        key: Key('family-${member.id}'),
        leading: const CircleAvatar(child: Icon(Icons.person_outline)),
        title: Text(member.fullName),
        subtitle: Text(details),
        trailing: const Icon(Icons.edit_outlined),
        onTap: () => context.push('/account/family/${member.id}'),
      ),
    );
  }
}

/// Add ([id] null) or edit a family member.
class FamilyMemberScreen extends ConsumerWidget {
  const FamilyMemberScreen({super.key, this.id});

  final int? id;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final service = ref.read(accountServiceProvider);
    final memberId = id;
    Widget form(Patient? initial) => PatientForm(
      initial: initial,
      withRelationship: true,
      onSave: (input) async {
        if (memberId == null) {
          await service.addFamilyMember(input);
        } else {
          await service.updateFamilyMember(memberId, input);
        }
        if (context.mounted) savedAndBack(context, t);
      },
    );
    return Scaffold(
      appBar: AppBar(
        title: Text(memberId == null ? t.newFamilyMember : t.editFamilyMember),
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (memberId == null)
            form(null)
          else
            switch (ref.watch(familyMemberProvider(memberId))) {
              AsyncData(:final value) => form(value),
              AsyncError(:final error) => ErrorBanner(
                errorText(context, error),
              ),
              _ => const Center(child: CircularProgressIndicator()),
            },
        ],
      ),
    );
  }
}
