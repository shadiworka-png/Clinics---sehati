import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../app/providers.dart';
import '../models/billing.dart';
import '../record/record_service.dart';

/// The account's issued invoices (or a family member's), read live every time.
final myInvoicesProvider = FutureProvider.autoDispose<List<Invoice>>((
  ref,
) async {
  final patient = ref.watch(recordPatientProvider);
  final query = patient == null ? '' : '?patient=$patient';
  final data = await ref.read(apiClientProvider).getAny('me/invoices/$query');
  final list = data is Map ? (data['results'] as List? ?? const []) : const [];
  return list.cast<Map<String, dynamic>>().map(Invoice.fromJson).toList();
});

final billingServiceProvider = Provider<BillingService>(BillingService.new);

class BillingService {
  BillingService(this._ref);
  final Ref _ref;

  /// Asks the wallet to charge the whole balance. Only the mock wallet exists for now.
  Future<WalletPayment> startWallet(int invoiceId, String phone) async {
    final json = await _ref.read(apiClientProvider).postJson(
      'me/invoices/$invoiceId/pay/',
      {'provider': 'mock', 'phone': phone},
    );
    return WalletPayment.fromJson(json);
  }

  /// The mock wallet's own "confirm" step; returns true when the payment went through.
  Future<bool> answerMock(String reference, {required bool accept}) async {
    final json = await _ref.read(apiClientProvider).postJson(
      'payments/mock/$reference/confirm/',
      {'result': accept ? 'succeeded' : 'failed'},
    );
    _ref.invalidate(myInvoicesProvider);
    return json['status'] == 'succeeded';
  }
}
