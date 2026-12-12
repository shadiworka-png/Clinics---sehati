/// Invoices as the patient sees them (Phase 7). Never cached on the phone.
library;

import 'prescriptions.dart' show ltr;

class InvoiceLine {
  const InvoiceLine(this.description, this.quantity, this.total);
  factory InvoiceLine.fromJson(Map<String, dynamic> j) => InvoiceLine(
    j['description'] as String,
    j['quantity'] as int,
    j['total'] as int,
  );
  final String description;
  final int quantity;
  final int total;
}

class InvoicePayment {
  const InvoicePayment({
    required this.id,
    required this.amount,
    required this.method,
    required this.status,
    required this.receipt,
  });
  factory InvoicePayment.fromJson(Map<String, dynamic> j) => InvoicePayment(
    id: j['id'] as int,
    amount: j['amount'] as int,
    method: j['method_label'] as String,
    status: j['status'] as String,
    receipt: (j['receipt_number'] as String?) ?? '',
  );
  final int id;
  final int amount;
  final String method;
  final String status;
  final String receipt;
}

class Invoice {
  const Invoice({
    required this.id,
    required this.number,
    required this.status,
    required this.facility,
    required this.lines,
    required this.total,
    required this.paid,
    required this.balance,
    required this.payments,
    required this.issuedAt,
  });
  factory Invoice.fromJson(Map<String, dynamic> j) {
    final f = j['facility'] as Map<String, dynamic>;
    final issued = j['issued_at'] as String? ?? j['created_at'] as String;
    return Invoice(
      id: j['id'] as int,
      number: ltr(j['number'] as String),
      status: j['status'] as String,
      facility: f['name'] as String,
      lines: [
        for (final l in j['lines'] as List)
          InvoiceLine.fromJson(l as Map<String, dynamic>),
      ],
      total: j['total'] as int,
      paid: j['paid'] as int,
      balance: j['balance'] as int,
      payments: [
        for (final p in j['payments'] as List)
          InvoicePayment.fromJson(p as Map<String, dynamic>),
      ],
      issuedAt: DateTime.parse(issued),
    );
  }
  final int id;
  final String number;
  final String status;
  final String facility;
  final List<InvoiceLine> lines;
  final int total;
  final int paid;
  final int balance;
  final List<InvoicePayment> payments;
  final DateTime issuedAt;
  bool get payable => status == 'issued' || status == 'partly_paid';
}

/// A wallet payment that is waiting for the wallet's answer.
class WalletPayment {
  const WalletPayment(this.reference, this.amount, this.mockConfirm);
  factory WalletPayment.fromJson(Map<String, dynamic> j) => WalletPayment(
    j['reference'] as String,
    j['amount'] as int,
    j['mock_confirm'] as bool? ?? false,
  );
  final String reference;
  final int amount;
  final bool mockConfirm;
}
