import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../account/account_service.dart';
import '../app/providers.dart';
import '../app/theme.dart';
import '../auth/auth_controller.dart';
import '../billing/billing_service.dart';
import '../l10n/gen/app_localizations.dart';
import '../models/billing.dart';
import '../models/prescriptions.dart' show ltr;
import '../record/medical_gate.dart';
import '../record/record_service.dart';
import '../widgets/error_banner.dart';

/// 3500 -> "3,500", kept left-to-right inside Arabic text.
String money(int amount) {
  final digits = amount.abs().toString();
  final grouped = digits.replaceAllMapped(
    RegExp(r'\B(?=(\d{3})+(?!\d))'),
    (_) => ',',
  );
  return ltr('${amount < 0 ? '-' : ''}$grouped');
}

String _day(DateTime d) {
  final aden = d.toUtc().add(const Duration(hours: 3));
  return '${aden.day}/${aden.month}/${aden.year}';
}

/// "فواتيري": issued invoices of the account and the family, and paying with a wallet.
class InvoicesScreen extends StatelessWidget {
  const InvoicesScreen({super.key});

  @override
  Widget build(BuildContext context) => const MedicalGate(child: _Invoices());
}

class _Invoices extends ConsumerWidget {
  const _Invoices();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final invoices = ref.watch(myInvoicesProvider);
    final family = ref.watch(familyProvider).value ?? const [];
    return Scaffold(
      key: const Key('invoices-screen'),
      appBar: AppBar(title: Text(t.invoicesTitle)),
      body: Column(
        children: [
          if (family.isNotEmpty)
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
              child: DropdownButtonFormField<int?>(
                initialValue: ref.watch(recordPatientProvider),
                decoration: InputDecoration(labelText: t.recordWhose),
                items: [
                  DropdownMenuItem<int?>(
                    value: null,
                    child: Text(t.recordSelf),
                  ),
                  for (final p in family)
                    DropdownMenuItem<int?>(
                      value: p.id,
                      child: Text(p.fullName),
                    ),
                ],
                onChanged: (id) =>
                    ref.read(recordPatientProvider.notifier).set(id),
              ),
            ),
          Expanded(
            child: switch (invoices) {
              AsyncData(:final value) => RefreshIndicator(
                onRefresh: () => ref.refresh(myInvoicesProvider.future),
                child: ListView(
                  padding: const EdgeInsets.all(12),
                  children: [
                    if (value.isEmpty)
                      Padding(
                        padding: const EdgeInsets.all(8),
                        child: Text(t.invoicesEmpty),
                      ),
                    for (final invoice in value) _InvoiceCard(invoice),
                  ],
                ),
              ),
              AsyncError(:final error) => ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  ErrorBanner(errorText(context, error)),
                  const SizedBox(height: 12),
                  OutlinedButton(
                    onPressed: () => ref.invalidate(myInvoicesProvider),
                    child: Text(t.retry),
                  ),
                ],
              ),
              _ => const Center(child: CircularProgressIndicator()),
            },
          ),
        ],
      ),
    );
  }
}

String _status(AppLocalizations t, String status) => switch (status) {
  'paid' => t.invoiceStatusPaid,
  'partly_paid' => t.invoiceStatusPartly,
  'void' => t.invoiceStatusVoid,
  _ => t.invoiceStatusIssued,
};

class _InvoiceCard extends ConsumerWidget {
  const _InvoiceCard(this.invoice);
  final Invoice invoice;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final paid = invoice.status == 'paid';
    final muted = const TextStyle(color: SehatiColors.inkMuted);
    return Card(
      key: Key('invoice-${invoice.id}'),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    invoice.facility,
                    style: const TextStyle(fontWeight: FontWeight.w700),
                  ),
                ),
                Text(
                  _status(t, invoice.status),
                  key: Key('invoice-status-${invoice.id}'),
                  style: TextStyle(
                    fontWeight: FontWeight.w700,
                    color: paid
                        ? SehatiColors.ok
                        : invoice.status == 'void'
                        ? SehatiColors.danger
                        : SehatiColors.warn,
                  ),
                ),
              ],
            ),
            Text(
              '${t.invoiceNumber(invoice.number)} · ${_day(invoice.issuedAt)}',
              style: muted,
            ),
            const Divider(),
            for (final line in invoice.lines)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 2),
                child: Row(
                  children: [
                    Expanded(
                      child: Text(
                        line.quantity > 1
                            ? '${line.description} × ${line.quantity}'
                            : line.description,
                      ),
                    ),
                    Text(t.yerAmount(money(line.total))),
                  ],
                ),
              ),
            const Divider(),
            _Sum(t.invoiceTotal, invoice.total, bold: true),
            _Sum(t.invoicePaid, invoice.paid),
            _Sum(
              t.invoiceBalance,
              invoice.balance,
              key: Key('invoice-balance-${invoice.id}'),
            ),
            if (invoice.payable) ...[
              const SizedBox(height: 8),
              FilledButton.icon(
                key: Key('pay-${invoice.id}'),
                onPressed: () => showModalBottomSheet<void>(
                  context: context,
                  isScrollControlled: true,
                  builder: (_) => _PaySheet(invoice),
                ),
                icon: const Icon(Icons.account_balance_wallet_outlined),
                label: Text(t.invoicePay),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _Sum extends StatelessWidget {
  const _Sum(this.label, this.amount, {super.key, this.bold = false});
  final String label;
  final int amount;
  final bool bold;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final style = TextStyle(fontWeight: bold ? FontWeight.w700 : null);
    return Row(
      children: [
        Expanded(child: Text(label, style: style)),
        Text(t.yerAmount(money(amount)), style: style),
      ],
    );
  }
}

/// Pay the whole balance: the wallet number, then (for the mock wallet) a confirm step that
/// stands in for the wallet's own screen.
class _PaySheet extends ConsumerStatefulWidget {
  const _PaySheet(this.invoice);
  final Invoice invoice;

  @override
  ConsumerState<_PaySheet> createState() => _PaySheetState();
}

class _PaySheetState extends ConsumerState<_PaySheet> {
  late final TextEditingController _phone;
  WalletPayment? _pending;
  String? _error;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    final auth = ref.read(authProvider);
    _phone = TextEditingController(text: auth is SignedIn ? auth.me.phone : '');
  }

  @override
  void dispose() {
    _phone.dispose();
    super.dispose();
  }

  Future<void> _run(Future<void> Function() call) async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await call();
    } catch (e) {
      if (mounted) setState(() => _error = errorText(context, e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _start() => _run(() async {
    final pending = await ref
        .read(billingServiceProvider)
        .startWallet(widget.invoice.id, _phone.text.trim());
    if (mounted) setState(() => _pending = pending);
  });

  Future<void> _answer(bool accept) => _run(() async {
    final t = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    final navigator = Navigator.of(context);
    final ok = await ref
        .read(billingServiceProvider)
        .answerMock(_pending!.reference, accept: accept);
    navigator.pop();
    messenger.showSnackBar(
      SnackBar(
        key: const Key('pay-result'),
        content: Text(ok ? t.invoicePaySucceeded : t.invoicePayFailed),
      ),
    );
  });

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final pending = _pending;
    return Padding(
      padding: EdgeInsets.fromLTRB(
        16,
        16,
        16,
        16 + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            t.invoicePayTitle,
            style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 8),
          if (pending == null) ...[
            Text(t.invoicePayHint(money(widget.invoice.balance))),
            const SizedBox(height: 12),
            TextField(
              key: const Key('wallet-phone'),
              controller: _phone,
              keyboardType: TextInputType.phone,
              textDirection: TextDirection.ltr,
              decoration: InputDecoration(labelText: t.invoiceWalletPhone),
            ),
            const SizedBox(height: 12),
            FilledButton(
              key: const Key('wallet-start'),
              onPressed: _busy ? null : _start,
              child: Text(t.invoicePayStart),
            ),
          ] else ...[
            Text(
              t.invoicePayPending,
              style: const TextStyle(color: SehatiColors.warn),
            ),
            if (pending.mockConfirm) ...[
              const SizedBox(height: 12),
              Card(
                key: const Key('mock-wallet'),
                color: SehatiColors.brand50,
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Text(
                        t.invoiceMockTitle,
                        style: const TextStyle(fontWeight: FontWeight.w700),
                      ),
                      Text(t.invoiceMockHint),
                      const SizedBox(height: 8),
                      Text(
                        '${t.yerAmount(money(pending.amount))} · ${ltr(pending.reference)}',
                        style: const TextStyle(fontWeight: FontWeight.w700),
                      ),
                      const SizedBox(height: 8),
                      Row(
                        children: [
                          Expanded(
                            child: FilledButton(
                              key: const Key('mock-confirm'),
                              onPressed: _busy ? null : () => _answer(true),
                              child: Text(t.invoiceMockConfirm),
                            ),
                          ),
                          const SizedBox(width: 8),
                          Expanded(
                            child: OutlinedButton(
                              key: const Key('mock-decline'),
                              onPressed: _busy ? null : () => _answer(false),
                              child: Text(t.invoiceMockDecline),
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
            ],
          ],
          if (_error != null) ...[
            const SizedBox(height: 8),
            ErrorBanner(_error!),
          ],
        ],
      ),
    );
  }
}
