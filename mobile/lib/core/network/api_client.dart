import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

import '../models/portal_models.dart';

class ApiException implements Exception {
  const ApiException(this.message, {this.statusCode, this.code});

  final String message;
  final int? statusCode;
  final String? code;

  @override
  String toString() => message;
}

/// Thrown when a staff/admin user (without CUSTOMER role) attempts to sign into the Customer Mobile App.
class CustomerRoleOnlyException extends ApiException {
  const CustomerRoleOnlyException(super.message) : super(statusCode: 403, code: 'CUSTOMER_ROLE_REQUIRED');
}

class CustomerApiClient {
  CustomerApiClient({
    String? baseUrl,
    http.Client? httpClient,
  })  : _baseUrl = _normalizeUrl(baseUrl ?? defaultApiBaseUrl()),
        _http = httpClient ?? http.Client();

  String _baseUrl;
  String? _token;
  String? _companyId;
  String? _branchId;
  bool isKm = false;
  final http.Client _http;

  String get baseUrl => _baseUrl;

  void setBaseUrl(String nextUrl) {
    _baseUrl = _normalizeUrl(nextUrl);
  }

  void setAuthContext({String? token, String? companyId, String? branchId}) {
    _token = token;
    _companyId = companyId;
    _branchId = branchId;
  }

  static String defaultApiBaseUrl() {
    if (!kIsWeb && defaultTargetPlatform == TargetPlatform.android) {
      return 'http://10.0.2.2:8000/api/v1';
    }
    return 'http://127.0.0.1:8000/api/v1';
  }

  static String _normalizeUrl(String url) {
    final trimmed = url.trim();
    if (trimmed.isEmpty) return defaultApiBaseUrl();
    return trimmed.endsWith('/') ? trimmed.substring(0, trimmed.length - 1) : trimmed;
  }

  Map<String, String> _buildHeaders({String? idempotencyKey}) {
    final headers = <String, String>{
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    };
    if (_token != null && _token!.isNotEmpty) {
      headers['Authorization'] = 'Bearer $_token';
    }
    if (_companyId != null && _companyId!.isNotEmpty) {
      headers['X-Company-ID'] = _companyId!;
    }
    if (_branchId != null && _branchId!.isNotEmpty) {
      headers['X-Branch-ID'] = _branchId!;
    }
    if (idempotencyKey != null && idempotencyKey.isNotEmpty) {
      headers['Idempotency-Key'] = idempotencyKey;
    }
    return headers;
  }

  Future<dynamic> requestJson(
    String method,
    String path, {
    Map<String, dynamic>? body,
    String? idempotencyKey,
  }) async {
    final uri = Uri.parse('$_baseUrl$path');
    final headers = _buildHeaders(idempotencyKey: idempotencyKey);
    late http.Response res;

    try {
      switch (method.toUpperCase()) {
        case 'GET':
          res = await _http.get(uri, headers: headers).timeout(const Duration(seconds: 20));
          break;
        case 'POST':
          res = await _http
              .post(uri, headers: headers, body: body != null ? jsonEncode(body) : '{}')
              .timeout(const Duration(seconds: 20));
          break;
        case 'PATCH':
          res = await _http
              .patch(uri, headers: headers, body: body != null ? jsonEncode(body) : '{}')
              .timeout(const Duration(seconds: 20));
          break;
        case 'DELETE':
          res = await _http.delete(uri, headers: headers).timeout(const Duration(seconds: 20));
          break;
        default:
          throw ApiException('Unsupported HTTP method: $method');
      }
    } catch (e) {
      if (e is ApiException) rethrow;
      throw ApiException(
        isKm
            ? 'មិនអាចភ្ជាប់ទៅម៉ាស៊ីនមេ API ($_baseUrl) បានទេ។ សូមពិនិត្យការតភ្ជាប់។'
            : 'Cannot reach ERP API server ($_baseUrl). Ensure backend is running on port 8000.',
      );
    }

    if (res.statusCode < 200 || res.statusCode >= 300) {
      String errMsg = 'API Error (${res.statusCode})';
      String? errCode;
      try {
        final decoded = jsonDecode(utf8.decode(res.bodyBytes));
        if (decoded is Map<String, dynamic>) {
          final errObj = decoded['error'];
          if (errObj is Map<String, dynamic>) {
            errCode = errObj['code']?.toString();
            final kmMsg = errObj['message_km']?.toString();
            final enMsg = errObj['message']?.toString();
            errMsg = (isKm && kmMsg != null && kmMsg.isNotEmpty)
                ? kmMsg
                : (enMsg ?? decoded['message']?.toString() ?? errMsg);
          } else if (decoded['detail'] != null) {
            errMsg = decoded['detail'].toString();
          } else if (decoded['message'] != null) {
            errMsg = decoded['message'].toString();
          }
        }
      } catch (_) {}
      throw ApiException(errMsg, statusCode: res.statusCode, code: errCode);
    }

    if (res.bodyBytes.isEmpty) return <String, dynamic>{};
    return jsonDecode(utf8.decode(res.bodyBytes));
  }

  /// Signs in and strictly verifies that the authenticated account holds the `CUSTOMER` role.
  Future<({String token, AuthUserSession user})> loginCustomer({
    required String usernameOrEmail,
    required String password,
    String? totpCode,
    required String roleDeniedMessage,
  }) async {
    final payload = <String, dynamic>{
      'username_or_email': usernameOrEmail.trim(),
      'password': password,
      if (totpCode != null && totpCode.trim().isNotEmpty) 'totp_code': totpCode.trim(),
    };
    final data = await requestJson('POST', '/auth/login', body: payload) as Map<String, dynamic>;
    final token = (data['access_token'] ?? '').toString();
    final user = AuthUserSession.fromJson(data['user'] as Map<String, dynamic>? ?? const {});

    if (!user.isCustomerRole) {
      // Strictly reject staff/admin accounts from using the Customer-only mobile app
      try {
        await _http.post(
          Uri.parse('$_baseUrl/auth/logout'),
          headers: <String, String>{'Authorization': 'Bearer $token'},
        );
      } catch (_) {}
      throw CustomerRoleOnlyException(roleDeniedMessage);
    }

    setAuthContext(
      token: token,
      companyId: user.companyId,
      branchId: user.assignedBranchIds.isNotEmpty ? user.assignedBranchIds.first : null,
    );
    return (token: token, user: user);
  }

  Future<({String token, AuthUserSession user})> registerCustomer({
    required String username,
    required String email,
    required String password,
    required String fullNameEn,
    String fullNameKm = '',
    String? companyNameEn,
    String? phone,
    String? vatTin,
    String? address,
    String province = 'Phnom Penh',
  }) async {
    final data = await requestJson(
      'POST',
      '/customer-portal/register',
      body: <String, dynamic>{
        'username': username.trim(),
        'email': email.trim(),
        'password': password,
        'full_name_en': fullNameEn.trim(),
        'full_name_km': fullNameKm.trim(),
        'customer_type': (companyNameEn != null && companyNameEn.trim().isNotEmpty) ? 'CORPORATE' : 'INDIVIDUAL',
        if (companyNameEn != null && companyNameEn.trim().isNotEmpty) 'company_name_en': companyNameEn.trim(),
        if (phone != null && phone.trim().isNotEmpty) 'phone': phone.trim(),
        if (vatTin != null && vatTin.trim().isNotEmpty) 'vat_tin': vatTin.trim(),
        if (address != null && address.trim().isNotEmpty) 'address': address.trim(),
        'province': province,
      },
    ) as Map<String, dynamic>;

    final token = (data['access_token'] ?? '').toString();
    final user = AuthUserSession.fromJson(data['user'] as Map<String, dynamic>? ?? const {});
    setAuthContext(
      token: token,
      companyId: user.companyId,
      branchId: user.assignedBranchIds.isNotEmpty ? user.assignedBranchIds.first : null,
    );
    return (token: token, user: user);
  }

  Future<({Uint8List bytes, String contentType})> downloadAuthenticatedDocument(String path) async {
    final uri = Uri.parse('$_baseUrl$path');
    final res = await _http.get(uri, headers: _buildHeaders()).timeout(const Duration(seconds: 20));
    if (res.statusCode < 200 || res.statusCode >= 300) {
      throw ApiException('Failed to load document (${res.statusCode})', statusCode: res.statusCode);
    }
    return (
      bytes: res.bodyBytes,
      contentType: res.headers['content-type'] ?? 'application/octet-stream',
    );
  }
}
