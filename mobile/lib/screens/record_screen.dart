import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../account/account_service.dart';
import '../account/legal.dart';
import '../app/theme.dart';
import '../l10n/gen/app_localizations.dart';
import '../models/labs.dart';
import '../models/prescriptions.dart';
import '../models/record.dart';
import '../record/medical_gate.dart';
import '../record/record_service.dart';
import '../widgets/common.dart';
import '../widgets/error_banner.dart';

String _day(DateTime d) => '${d.day}/${d.month}/${d.year}';

String _time(DateTime d) {
  final aden = d.toUtc().add(const Duration(hours: 3));
  final mm = aden.minute.toString().padLeft(2, '0');
  return '${_day(aden)} ${aden.hour}:$mm';
}

/// "سجلي الطبي": record, consents, requests and access log, behind the app lock.
class RecordScreen extends StatelessWidget {
  const RecordScreen({super.key, this.initialTab = 0});
  final int initialTab;

  @override
  Widget build(BuildContext context) => MedicalGate(
    child: RecordConsentGate(child: _RecordTabs(initialTab: initialTab)),
  );
}

class _RecordTabs extends ConsumerWidget {
  const _RecordTabs({required this.initialTab});
  final int initialTab;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    return DefaultTabController(
      length: 6,
      initialIndex: initialTab.clamp(0, 5),
      child: Scaffold(
        key: const Key('record-screen'),
        appBar: AppBar(
          title: Text(t.recordTitle),
          bottom: TabBar(
            isScrollable: true,
            tabs: [
              Tab(key: const Key('tab-record'), text: t.recordTabRecord),
              Tab(key: const Key('tab-consents'), text: t.recordTabConsents),
              Tab(key: const Key('tab-requests'), text: t.recordTabRequests),
              Tab(key: const Key('tab-log'), text: t.recordTabLog),
              Tab(key: const Key('tab-labs'), text: t.recordTabLabs),
              Tab(key: const Key('tab-rx'), text: t.recordTabRx),
            ],
          ),
        ),
        body: const Column(
          children: [
            _WhosePicker(),
            Expanded(
              child: TabBarView(
                children: [
                  _RecordTab(),
                  _ConsentsTab(),
                  _RequestsTab(),
                  _LogTab(),
                  _LabsTab(),
                  _RxTab(),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _WhosePicker extends ConsumerWidget {
  const _WhosePicker();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final family = ref.watch(familyProvider).value ?? const [];
    if (family.isEmpty) return const SizedBox.shrink();
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
      child: DropdownButtonFormField<int?>(
        key: const Key('record-whose'),
        initialValue: ref.watch(recordPatientProvider),
        decoration: InputDecoration(labelText: t.recordWhose),
        items: [
          DropdownMenuItem<int?>(value: null, child: Text(t.recordSelf)),
          for (final p in family)
            DropdownMenuItem<int?>(value: p.id, child: Text(p.fullName)),
        ],
        onChanged: (id) => ref.read(recordPatientProvider.notifier).set(id),
      ),
    );
  }
}

/// Loading / error / data for one provider, with pull-to-refresh.
Widget _async<T>(
  BuildContext context,
  WidgetRef ref,
  FutureProvider<T> provider,
  Widget Function(T value) builder,
) {
  final value = ref.watch(provider);
  return switch (value) {
    AsyncData<T>(:final value) => RefreshIndicator(
      onRefresh: () => ref.refresh(provider.future),
      child: builder(value),
    ),
    AsyncError(:final error) => ListView(
      padding: const EdgeInsets.all(16),
      children: [
        ErrorBanner(errorText(context, error)),
        const SizedBox(height: 12),
        OutlinedButton(
          onPressed: () => ref.invalidate(provider),
          child: Text(AppLocalizations.of(context).retry),
        ),
      ],
    ),
    _ => const Center(child: CircularProgressIndicator()),
  };
}

class _RecordTab extends ConsumerWidget {
  const _RecordTab();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    return _async(context, ref, medicalRecordProvider, (r) {
      String or(String v) => v.isEmpty ? t.recordUnknown : v;
      return ListView(
        padding: const EdgeInsets.all(12),
        children: [
          Section(
            title: t.recordProfile,
            children: [
              Container(
                key: const Key('record-allergies'),
                width: double.infinity,
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: r.profile.allergies.isEmpty
                      ? null
                      : const Color(0xFFFEF2F2),
                  border: Border.all(
                    color: r.profile.allergies.isEmpty
                        ? SehatiColors.line
                        : const Color(0xFFFECACA),
                  ),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Text(
                  '${t.recordAllergies}: ${r.profile.allergies.isEmpty ? t.recordNoAllergies : r.profile.allergies}',
                  style: TextStyle(
                    fontWeight: FontWeight.w700,
                    color: r.profile.allergies.isEmpty
                        ? SehatiColors.ink
                        : SehatiColors.danger,
                  ),
                ),
              ),
              const SizedBox(height: 8),
              IconLine(
                Icons.healing,
                '${t.recordChronic}: ${or(r.profile.chronicConditions)}',
              ),
              IconLine(
                Icons.medication,
                '${t.recordMedications}: ${or(r.profile.medications)}',
              ),
              IconLine(
                Icons.bloodtype,
                '${t.recordBloodType}: ${or(r.profile.bloodType)}',
              ),
            ],
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(4, 12, 4, 4),
            child: Text(
              t.recordVisits,
              style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
            ),
          ),
          if (r.visits.isEmpty)
            Padding(
              padding: const EdgeInsets.all(8),
              child: Text(t.recordNoVisits),
            ),
          for (final v in r.visits) _VisitCard(v),
          if (r.files.isNotEmpty)
            Section(
              title: t.recordFiles,
              children: [
                Text(
                  t.recordFilesHint,
                  style: const TextStyle(color: SehatiColors.inkMuted),
                ),
                for (final f in r.files)
                  IconLine(
                    Icons.description_outlined,
                    '${f.title} · ${_day(f.createdAt)}'
                    '${f.byPatient ? ' · ${t.recordByPatient}' : (f.facility != null ? ' · ${f.facility}' : '')}',
                  ),
              ],
            ),
        ],
      );
    });
  }
}

class _VisitCard extends StatelessWidget {
  const _VisitCard(this.v);
  final Visit v;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    Widget part(String label, String text) => text.isEmpty
        ? const SizedBox.shrink()
        : Padding(
            padding: const EdgeInsets.only(top: 6),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  label,
                  style: const TextStyle(
                    color: SehatiColors.inkMuted,
                    fontSize: 13,
                  ),
                ),
                Text(text),
              ],
            ),
          );
    return Card(
      key: Key('visit-${v.id}'),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              t.recordVisitAt(_day(v.date), v.facility.name),
              style: const TextStyle(fontWeight: FontWeight.w700),
            ),
            Text(
              v.edited
                  ? '${v.doctor.name} · ${t.recordEdited(_day(v.updatedAt))}'
                  : v.doctor.name,
              style: const TextStyle(color: SehatiColors.inkMuted),
            ),
            if (v.diagnoses.isNotEmpty)
              part(
                t.recordDiagnoses,
                v.diagnoses
                    .map(
                      (d) =>
                          '${d.code} ${d.labelAr}${d.isPrimary ? ' (${t.recordPrimary})' : ''}',
                    )
                    .join('\n'),
              ),
            part(t.recordComplaint, v.complaint),
            part(t.recordExamination, v.examination),
            part(t.recordPlan, v.plan),
            if (v.followUp != null)
              part('', t.recordFollowUp(_day(v.followUp!))),
            if (v.addenda.isNotEmpty)
              part(t.recordAddenda, v.addenda.join('\n')),
          ],
        ),
      ),
    );
  }
}

class _ConsentsTab extends ConsumerWidget {
  const _ConsentsTab();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    return _async(context, ref, consentsProvider, (rows) {
      return ListView(
        padding: const EdgeInsets.all(12),
        children: [
          Text(t.consentsIntro),
          const SizedBox(height: 8),
          if (!rows.any((c) => c.active))
            Padding(
              padding: const EdgeInsets.all(8),
              child: Text(t.consentsEmpty),
            ),
          for (final c in rows)
            Card(
              key: Key('consent-${c.id}'),
              child: ListTile(
                title: Text(
                  c.doctor == null
                      ? t.consentFacility(c.facility.name)
                      : t.consentDoctor(c.doctor!.name, c.facility.name),
                ),
                subtitle: Text(
                  '${_day(c.startsAt)} · '
                  '${!c.active
                      ? t.consentRevoked
                      : c.endsAt != null
                      ? t.consentUntil(_time(c.endsAt!))
                      : t.consentUntilRevoked}',
                ),
                trailing: c.active
                    ? TextButton(
                        key: Key('revoke-${c.id}'),
                        style: TextButton.styleFrom(
                          foregroundColor: SehatiColors.danger,
                        ),
                        onPressed: () => _revoke(context, ref, c),
                        child: Text(t.consentRevoke),
                      )
                    : null,
              ),
            ),
          const SizedBox(height: 8),
          Text(
            t.consentGrantOnWeb,
            style: const TextStyle(color: SehatiColors.inkMuted),
          ),
        ],
      );
    });
  }

  Future<void> _revoke(BuildContext context, WidgetRef ref, Consent c) async {
    final t = AppLocalizations.of(context);
    final name = c.doctor?.name ?? c.facility.name;
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        content: Text(t.consentRevokeConfirm(name)),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: Text(t.cancel),
          ),
          TextButton(
            key: const Key('confirm-revoke'),
            onPressed: () => Navigator.pop(context, true),
            child: Text(t.consentRevoke),
          ),
        ],
      ),
    );
    if (ok != true || !context.mounted) return;
    final messenger = ScaffoldMessenger.of(context);
    try {
      await ref.read(recordServiceProvider).revoke(c.id);
      messenger.showSnackBar(SnackBar(content: Text(t.consentRevokedDone)));
    } on Object catch (e) {
      if (context.mounted) {
        messenger.showSnackBar(SnackBar(content: Text(errorText(context, e))));
      }
    }
  }
}

class _RequestsTab extends ConsumerWidget {
  const _RequestsTab();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    return _async(context, ref, consentRequestsProvider, (rows) {
      Future<void> answer(ConsentRequest r, bool accept) async {
        final messenger = ScaffoldMessenger.of(context);
        try {
          await ref.read(recordServiceProvider).answer(r.id, accept: accept);
          messenger.showSnackBar(
            SnackBar(
              content: Text(accept ? t.requestAccepted : t.requestDeclined),
            ),
          );
        } on Object catch (e) {
          if (context.mounted) {
            messenger.showSnackBar(
              SnackBar(content: Text(errorText(context, e))),
            );
          }
        }
      }

      return ListView(
        padding: const EdgeInsets.all(12),
        children: [
          if (rows.isEmpty)
            Padding(
              padding: const EdgeInsets.all(8),
              child: Text(t.requestsEmpty),
            ),
          for (final r in rows)
            Card(
              key: Key('request-${r.id}'),
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text(
                      t.requestFrom(
                        r.doctor.name,
                        r.facility.name,
                        r.patient.name,
                      ),
                    ),
                    const SizedBox(height: 8),
                    Row(
                      children: [
                        Expanded(
                          child: FilledButton(
                            key: Key('accept-${r.id}'),
                            onPressed: () => answer(r, true),
                            child: Text(t.requestAccept),
                          ),
                        ),
                        const SizedBox(width: 8),
                        Expanded(
                          child: OutlinedButton(
                            key: Key('decline-${r.id}'),
                            onPressed: () => answer(r, false),
                            child: Text(t.requestDecline),
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
        ],
      );
    });
  }
}

class _LogTab extends ConsumerWidget {
  const _LogTab();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    return _async(context, ref, accessLogProvider, (rows) {
      return ListView(
        padding: const EdgeInsets.all(12),
        children: [
          if (rows.isEmpty)
            Padding(padding: const EdgeInsets.all(8), child: Text(t.logEmpty)),
          for (final e in rows)
            Card(
              key: Key('log-${e.id}'),
              color: e.emergency ? const Color(0xFFFEF2F2) : null,
              child: ListTile(
                leading: Icon(
                  e.emergency ? Icons.warning_amber : Icons.visibility_outlined,
                  color: e.emergency
                      ? SehatiColors.danger
                      : SehatiColors.inkMuted,
                ),
                title: Text(
                  '${e.who} · ${e.label}'
                  '${e.emergency ? ' · ${t.logEmergency}' : ''}'
                  '${e.bySmsCode ? ' · ${t.logSms}' : ''}',
                ),
                subtitle: Text(
                  '${_time(e.at)}${e.facility != null ? ' · ${e.facility}' : ''}',
                ),
              ),
            ),
        ],
      );
    });
  }
}

String _labStatus(AppLocalizations t, String status) => switch (status) {
  'ordered' => t.labsStatusOrdered,
  'received' => t.labsStatusReceived,
  'sample_taken' => t.labsStatusSampleTaken,
  'in_progress' => t.labsStatusInProgress,
  'ready' => t.labsStatusReady,
  'cancelled' => t.labsStatusCancelled,
  _ => t.labsStatusExpired,
};

/// Lab orders: the code to show at the lab, choosing a lab, and the results once ready.
class _LabsTab extends ConsumerWidget {
  const _LabsTab();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    return _async(context, ref, labOrdersProvider, (orders) {
      return ListView(
        padding: const EdgeInsets.all(12),
        children: [
          if (orders.isEmpty)
            Padding(padding: const EdgeInsets.all(8), child: Text(t.labsEmpty)),
          for (final o in orders) _LabOrderCard(o),
        ],
      );
    });
  }
}

class _LabOrderCard extends ConsumerWidget {
  const _LabOrderCard(this.order);
  final LabOrder order;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final o = order;
    return Card(
      key: Key('lab-order-${o.id}'),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    _day(o.createdAt) + (o.urgent ? ' · ${t.labsUrgent}' : ''),
                    style: const TextStyle(fontWeight: FontWeight.w700),
                  ),
                ),
                Text(
                  _labStatus(t, o.status),
                  key: Key('lab-status-${o.id}'),
                  style: TextStyle(
                    fontWeight: FontWeight.w700,
                    color: o.ready ? SehatiColors.ok : SehatiColors.warn,
                  ),
                ),
              ],
            ),
            Text(
              t.labsOrderedBy(o.doctor, o.facility) +
                  (o.lab != null ? ' · ${t.labsAt(o.lab!)}' : ''),
              style: const TextStyle(color: SehatiColors.inkMuted),
            ),
            if (o.open) ...[
              const SizedBox(height: 8),
              Text(t.labsCode),
              SelectableText(
                o.code,
                key: Key('lab-code-${o.id}'),
                textDirection: TextDirection.ltr,
                style: const TextStyle(
                  fontSize: 24,
                  fontWeight: FontWeight.w700,
                  letterSpacing: 2,
                ),
              ),
              Text(
                t.labsCodeHint,
                style: const TextStyle(color: SehatiColors.inkMuted),
              ),
            ],
            const SizedBox(height: 8),
            for (final item in o.items) _LabItemLine(item),
            if (!o.ready && o.status != 'cancelled')
              Text(
                t.labsResultsLater,
                style: const TextStyle(color: SehatiColors.inkMuted),
              ),
            if (o.corrected)
              Text(
                t.labsCorrected,
                style: const TextStyle(color: SehatiColors.warn),
              ),
            if (o.total != null) Text(t.labsTotal(o.total!)),
            if (o.cancellable) ...[
              const SizedBox(height: 8),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  if (o.open)
                    FilledButton(
                      key: Key('choose-lab-${o.id}'),
                      onPressed: () => _choose(context, ref),
                      child: Text(t.labsChooseLab),
                    ),
                  OutlinedButton(
                    key: Key('cancel-lab-${o.id}'),
                    style: OutlinedButton.styleFrom(
                      foregroundColor: SehatiColors.danger,
                    ),
                    onPressed: () => _cancel(context, ref),
                    child: Text(t.labsCancel),
                  ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }

  Future<void> _choose(BuildContext context, WidgetRef ref) async {
    final t = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    final picked = await showModalBottomSheet<LabChoice>(
      context: context,
      isScrollControlled: true,
      builder: (context) => _LabChooser(order.id),
    );
    if (picked == null || !context.mounted) return;
    try {
      await ref.read(recordServiceProvider).chooseLab(order.id, picked.id);
      messenger.showSnackBar(
        SnackBar(content: Text(t.labsChosen(picked.name))),
      );
    } on Object catch (e) {
      if (context.mounted) {
        messenger.showSnackBar(SnackBar(content: Text(errorText(context, e))));
      }
    }
  }

  Future<void> _cancel(BuildContext context, WidgetRef ref) async {
    final t = AppLocalizations.of(context);
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        content: Text(t.labsCancelConfirm),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: Text(t.cancel),
          ),
          TextButton(
            key: const Key('confirm-cancel-lab'),
            onPressed: () => Navigator.pop(context, true),
            child: Text(t.labsCancel),
          ),
        ],
      ),
    );
    if (ok != true || !context.mounted) return;
    final messenger = ScaffoldMessenger.of(context);
    try {
      await ref.read(recordServiceProvider).cancelLabOrder(order.id);
      messenger.showSnackBar(SnackBar(content: Text(t.labsCancelled)));
    } on Object catch (e) {
      if (context.mounted) {
        messenger.showSnackBar(SnackBar(content: Text(errorText(context, e))));
      }
    }
  }
}

class _LabItemLine extends StatelessWidget {
  const _LabItemLine(this.item);
  final LabItem item;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final value = item.value;
    final flag = switch (item.flag) {
      'low' => ' · ${t.labsFlagLow}',
      'high' => ' · ${t.labsFlagHigh}',
      _ => '',
    };
    return Padding(
      key: Key('lab-item-${item.id}'),
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            value == null || value.isEmpty
                ? item.test.nameAr
                : '${item.test.nameAr}: ${measure('$value ${item.test.unit}'.trim())}$flag',
            style: TextStyle(
              fontWeight: FontWeight.w600,
              color: item.abnormal ? SehatiColors.danger : SehatiColors.ink,
            ),
          ),
          if (value != null && item.test.reference.isNotEmpty)
            Text(
              t.labsReference(item.test.reference),
              style: const TextStyle(color: SehatiColors.inkMuted),
            ),
        ],
      ),
    );
  }
}

class _LabChooser extends ConsumerWidget {
  const _LabChooser(this.orderId);
  final int orderId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    return SafeArea(
      child: SizedBox(
        height: MediaQuery.sizeOf(context).height * 0.7,
        child: _async(context, ref, labChoicesProvider(orderId), (labs) {
          return ListView(
            key: const Key('lab-chooser'),
            padding: const EdgeInsets.all(12),
            children: [
              Text(
                t.labsChooseHint,
                style: const TextStyle(color: SehatiColors.inkMuted),
              ),
              if (labs.isEmpty)
                Padding(
                  padding: const EdgeInsets.all(8),
                  child: Text(t.labsNoLabs),
                ),
              for (final lab in labs)
                Card(
                  child: ListTile(
                    key: Key('lab-choice-${lab.id}'),
                    leading: const Icon(Icons.biotech_outlined),
                    title: Text(lab.name),
                    subtitle: Text(
                      '${lab.district} · ${lab.address}\n'
                      '${t.labsLabLine(lab.total, lab.hours)}',
                    ),
                    isThreeLine: true,
                    onTap: () => Navigator.pop(context, lab),
                  ),
                ),
            ],
          );
        }),
      ),
    );
  }
}

String _rxStatus(AppLocalizations t, String status) => switch (status) {
  'active' => t.rxStatusActive,
  'partly_dispensed' => t.rxStatusPartly,
  'dispensed' => t.rxStatusDispensed,
  'cancelled' => t.rxStatusCancelled,
  _ => t.rxStatusExpired,
};

/// Prescriptions: the code to show at any pharmacy, what was dispensed, and pharmacies with stock.
class _RxTab extends ConsumerWidget {
  const _RxTab();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    return _async(context, ref, prescriptionsProvider, (list) {
      return ListView(
        padding: const EdgeInsets.all(12),
        children: [
          if (list.isEmpty)
            Padding(padding: const EdgeInsets.all(8), child: Text(t.rxEmpty)),
          for (final rx in list) _RxCard(rx),
        ],
      );
    });
  }
}

class _RxCard extends StatelessWidget {
  const _RxCard(this.rx);
  final Prescription rx;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final done = rx.status == 'dispensed';
    return Card(
      key: Key('rx-${rx.id}'),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    _day(rx.issuedAt),
                    style: const TextStyle(fontWeight: FontWeight.w700),
                  ),
                ),
                Text(
                  _rxStatus(t, rx.status),
                  key: Key('rx-status-${rx.id}'),
                  style: TextStyle(
                    fontWeight: FontWeight.w700,
                    color: done ? SehatiColors.ok : SehatiColors.warn,
                  ),
                ),
              ],
            ),
            Text(
              t.rxPrescribedBy(rx.doctor, rx.facility),
              style: const TextStyle(color: SehatiColors.inkMuted),
            ),
            if (rx.open) ...[
              const SizedBox(height: 8),
              Text(t.rxCode),
              SelectableText(
                rx.code,
                key: Key('rx-code-${rx.id}'),
                textDirection: TextDirection.ltr,
                style: const TextStyle(
                  fontSize: 24,
                  fontWeight: FontWeight.w700,
                  letterSpacing: 2,
                ),
              ),
              Text(
                '${t.rxCodeHint} ${t.rxValidUntil(_day(rx.validUntil))}',
                style: const TextStyle(color: SehatiColors.inkMuted),
              ),
            ],
            const SizedBox(height: 8),
            for (final item in rx.items)
              Padding(
                key: Key('rx-item-${item.id}'),
                padding: const EdgeInsets.symmetric(vertical: 4),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      item.drug,
                      style: const TextStyle(fontWeight: FontWeight.w600),
                    ),
                    Text(item.dose),
                    if (item.instructions.isNotEmpty)
                      Text(
                        item.instructions,
                        style: const TextStyle(color: SehatiColors.inkMuted),
                      ),
                    Text(
                      t.rxDueLine(item.dispensed, item.quantity),
                      style: const TextStyle(color: SehatiColors.inkMuted),
                    ),
                  ],
                ),
              ),
            for (final pharmacy in rx.dispensedAt)
              Text(
                t.rxDispensedAt(pharmacy),
                style: const TextStyle(color: SehatiColors.inkMuted),
              ),
            if (rx.open) ...[
              const SizedBox(height: 8),
              OutlinedButton.icon(
                key: Key('find-pharmacy-${rx.id}'),
                icon: const Icon(Icons.local_pharmacy_outlined),
                label: Text(t.rxFindPharmacy),
                onPressed: () => showModalBottomSheet<void>(
                  context: context,
                  isScrollControlled: true,
                  builder: (context) => _PharmacyList(rx),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _PharmacyList extends ConsumerWidget {
  const _PharmacyList(this.rx);
  final Prescription rx;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final due = rx.items.where((i) => i.due > 0).length;
    return SafeArea(
      child: SizedBox(
        height: MediaQuery.sizeOf(context).height * 0.7,
        child: _async(context, ref, pharmacyChoicesProvider(rx.id), (list) {
          return ListView(
            key: const Key('pharmacy-list'),
            padding: const EdgeInsets.all(12),
            children: [
              Text(
                t.rxPharmaciesHint,
                style: const TextStyle(color: SehatiColors.inkMuted),
              ),
              if (list.isEmpty)
                Padding(
                  padding: const EdgeInsets.all(8),
                  child: Text(t.rxNoPharmacies),
                ),
              for (final p in list)
                Card(
                  child: ListTile(
                    key: Key('pharmacy-${p.id}'),
                    leading: const Icon(Icons.local_pharmacy_outlined),
                    title: Text(p.name),
                    subtitle: Text(
                      [
                        '${p.district} · ${p.address} · ${ltr(p.phone)}',
                        p.missing.isEmpty
                            ? t.rxHasAll
                            : t.rxHasSome(p.have, due),
                        if (p.limited.isNotEmpty) t.rxLimitedNote,
                      ].join('\n'),
                    ),
                    isThreeLine: true,
                  ),
                ),
            ],
          );
        }),
      ),
    );
  }
}
