import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/api_client.dart';
import '../api/api_error.dart';
import '../app/providers.dart';
import '../push/push_controller.dart';
import 'token_store.dart';

class Me {
  const Me({
    required this.id,
    required this.phone,
    required this.fullName,
    this.termsCurrent = true,
    this.recordConsentCurrent = true,
  });

  factory Me.fromJson(Map<String, dynamic> json) => Me(
    id: json['id'] as int,
    phone: json['phone'] as String,
    fullName: (json['full_name'] as String?) ?? '',
    termsCurrent: (json['terms_current'] as bool?) ?? true,
    recordConsentCurrent: (json['record_consent_current'] as bool?) ?? true,
  );

  final int id;
  final String phone;
  final String fullName;

  /// The current terms and privacy policy are accepted (unknown offline: true).
  final bool termsCurrent;

  /// The record-sharing explainer has been read.
  final bool recordConsentCurrent;
}

sealed class AuthState {
  const AuthState();
}

class AuthLoading extends AuthState {
  const AuthLoading();
}

class SignedOut extends AuthState {
  const SignedOut();
}

class SignedIn extends AuthState {
  const SignedIn(this.me);
  final Me me;
}

/// What happened after the SMS code was checked.
enum VerifyOutcome { signedIn, newAccount, staffAccount }

class AuthController extends Notifier<AuthState> {
  ApiClient get _api => ref.read(apiClientProvider);
  TokenStore get _tokens => ref.read(tokenStoreProvider);

  @override
  AuthState build() {
    ref.read(apiClientProvider).onSignedOut = () => state = const SignedOut();
    Future.microtask(restore);
    return const AuthLoading();
  }

  /// On start: reuse a saved session. Offline with a saved session still counts as
  /// signed in, so cached screens keep working on a weak connection.
  Future<void> restore() async {
    final saved = await _tokens.read();
    if (saved == null) {
      state = const SignedOut();
      return;
    }
    try {
      state = SignedIn(Me.fromJson(await _api.getJson('me/')));
      unawaited(ref.read(pushRegistrationProvider).register());
    } on ApiError catch (e) {
      if (e.offline) {
        state = const SignedIn(Me(id: 0, phone: '', fullName: ''));
      } else {
        await _tokens.clear();
        state = const SignedOut();
      }
    }
  }

  Future<void> requestCode(String phone) async {
    await _api.postJson('auth/otp/request/', {'phone': phone}, false);
  }

  Future<VerifyOutcome> verify({
    required String phone,
    required String code,
    String fullName = '',
  }) async {
    final body = await _api.postJson('auth/otp/verify/', {
      'phone': phone,
      'code': code,
      'full_name': fullName.trim(),
      // The sign-in screen states that continuing accepts the terms.
      'accept_terms': true,
    }, false);
    // Admins and facility owners need their authenticator app: they use the web dashboard.
    if (body['mfa_required'] == true || body['mfa_setup_required'] == true) {
      return VerifyOutcome.staffAccount;
    }
    await _tokens.write(
      Tokens(
        access: body['access'] as String,
        refresh: body['refresh'] as String,
      ),
    );
    state = SignedIn(Me.fromJson(await _api.getJson('me/')));
    unawaited(ref.read(pushRegistrationProvider).register());
    return body['created'] == true
        ? VerifyOutcome.newAccount
        : VerifyOutcome.signedIn;
  }

  Future<void> updateName(String fullName) async {
    final me = await _api.patchJson('me/', {'full_name': fullName.trim()});
    state = SignedIn(Me.fromJson(me));
  }

  Future<void> acceptTerms() async {
    state = SignedIn(Me.fromJson(await _api.postJson('me/terms/')));
  }

  Future<void> acceptRecordConsent() async {
    state = SignedIn(Me.fromJson(await _api.postJson('me/record-consent/')));
  }

  /// Revokes the refresh token on the server when possible, and always forgets the
  /// session and cached data on this phone.
  Future<void> logout() async {
    await ref.read(pushRegistrationProvider).unregister();
    final saved = await _tokens.read();
    if (saved != null) {
      try {
        await _api.postJson('auth/logout/', {'refresh': saved.refresh});
      } on ApiError {
        // Offline or already expired: the local session is removed anyway.
      }
    }
    await _tokens.clear();
    await ref.read(onLogoutProvider)();
    state = const SignedOut();
  }
}
