import 'dart:async';
import 'dart:convert';
import 'dart:io' show Platform, SocketException;

import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart'
    show debugPrint, kDebugMode, kIsWeb, kReleaseMode;
import 'package:http/http.dart' as http;

import '../constants/app_constants.dart';
import '../storage/token_storage.dart';

String get defaultBaseUrl => ApiClient.baseUrl;

class ApiClient {
  ApiClient._();

  /// Primary Production Render Backend (Single source of truth)
  static const String productionBaseUrl =
      'https://algoverse-api-cthi.onrender.com/api/v1';

  static const String defaultBaseUrl = productionBaseUrl;

  /// Resolves the effective base URL.
  /// Release APKs ALWAYS resolve to [productionBaseUrl].
  static String resolveBaseUrl() {
    const fromEnv = String.fromEnvironment('BASE_URL');
    if (fromEnv.isNotEmpty) {
      // In release builds: Never permit emulator or localhost addresses
      if (kReleaseMode &&
          (fromEnv.contains('10.0.2.2') ||
              fromEnv.contains('127.0.0.1') ||
              fromEnv.contains('localhost'))) {
        return productionBaseUrl;
      }
      return fromEnv.endsWith('/api/v1') ? fromEnv : '$fromEnv/api/v1';
    }

    // Optional debug override only in debug mode
    if (kDebugMode) {
      const useLocal =
          bool.fromEnvironment('USE_LOCAL_BACKEND', defaultValue: false);
      if (useLocal) {
        if (kIsWeb) return 'http://127.0.0.1:8000/api/v1';
        if (Platform.isAndroid) return 'http://10.0.2.2:8000/api/v1';
        return 'http://127.0.0.1:8000/api/v1';
      }
    }

    // RELEASE + fallback must always be Render productionBaseUrl
    return productionBaseUrl;
  }

  static String get baseUrl => resolveBaseUrl();

  static String get host {
    final b = baseUrl;
    if (b.endsWith('/api/v1')) {
      return b.substring(0, b.length - '/api/v1'.length);
    }
    return b;
  }

  /// Fire-and-forget lightweight ping to warm up Render server on app/login init
  static void warmBackend() {
    unawaited(() async {
      try {
        await http
            .get(Uri.parse('$host/docs'))
            .timeout(const Duration(seconds: 10));
      } catch (_) {
        // Silently ignored; wake-up ping only
      }
    }());
  }

  /// Configured Dio instance with 60-second timeouts & cold start interceptor
  static final Dio dio = _initDio();

  static Dio _initDio() {
    assert(() {
      debugPrint('[ApiClient] baseUrl = $baseUrl');
      return true;
    }());

    final client = Dio(
      BaseOptions(
        baseUrl: baseUrl,
        connectTimeout: const Duration(seconds: 60),
        receiveTimeout: const Duration(seconds: 60),
        sendTimeout: const Duration(seconds: 60),
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
        },
      ),
    );

    client.interceptors.add(
      InterceptorsWrapper(
        onError: (DioException error, ErrorInterceptorHandler handler) {
          if (error.type == DioExceptionType.connectionTimeout ||
              error.type == DioExceptionType.receiveTimeout ||
              error.type == DioExceptionType.sendTimeout ||
              error.type == DioExceptionType.connectionError ||
              error.error is TimeoutException) {
            final friendlyException = DioException(
              requestOptions: error.requestOptions,
              error: serverSpinningUpMessage,
              message: serverSpinningUpMessage,
              type: error.type,
              response: error.response,
            );
            return handler.reject(friendlyException);
          }
          return handler.next(error);
        },
      ),
    );

    return client;
  }

  static const String serverSpinningUpMessage =
      'Server is waking up (cold start). Please wait a few seconds and try again.';

  static Future<T> _guard<T>(Future<T> Function() call) async {
    try {
      return await call();
    } on TimeoutException {
      throw Exception(serverSpinningUpMessage);
    } on SocketException {
      throw Exception(serverSpinningUpMessage);
    } on DioException catch (e) {
      if (e.type == DioExceptionType.connectionTimeout ||
          e.type == DioExceptionType.receiveTimeout ||
          e.type == DioExceptionType.sendTimeout ||
          e.type == DioExceptionType.connectionError ||
          e.error is TimeoutException) {
        throw Exception(serverSpinningUpMessage);
      }
      throw Exception(e.message ?? serverSpinningUpMessage);
    } catch (e) {
      final msg = e.toString().toLowerCase();
      if (msg.contains('timeoutexception') ||
          msg.contains('timed out') ||
          msg.contains('future not completed') ||
          msg.contains('connection refused') ||
          msg.contains('failed host lookup') ||
          msg.contains('network is unreachable') ||
          msg.contains('socketexception') ||
          msg.contains('clientexception')) {
        throw Exception(serverSpinningUpMessage);
      }
      rethrow;
    }
  }

  /// Global callback triggered on 401 Unauthorized / expired session.
  static void Function()? onUnauthorizedSession;

  static Future<Map<String, String>> _authHeaders({String? token}) async {
    final effectiveToken = token ?? await TokenStorage.getAccessToken();
    return {
      if (effectiveToken != null && effectiveToken.isNotEmpty)
        'Authorization': 'Bearer $effectiveToken',
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    };
  }

  static Future<Map<String, dynamic>> _handleResponse(
    http.Response response,
  ) async {
    Map<String, dynamic> body = {};

    if (response.body.isNotEmpty) {
      try {
        body = jsonDecode(response.body) as Map<String, dynamic>;
      } catch (_) {
        body = {};
      }
    }

    if (response.statusCode < 200 || response.statusCode >= 300) {
      if (response.statusCode == 401) {
        onUnauthorizedSession?.call();
        throw Exception('Session expired. Please log in again.');
      }
      String? errorMessage;
      if (body['detail'] != null) {
        if (body['detail'] is List) {
          final list = body['detail'] as List;
          if (list.isNotEmpty && list.first is Map && list.first['msg'] != null) {
            errorMessage = list.first['msg'].toString();
          } else {
            errorMessage = body['detail'].toString();
          }
        } else {
          errorMessage = body['detail']?.toString();
        }
      } else if (body['message'] != null) {
        errorMessage = body['message']?.toString();
      }

      throw Exception(
        errorMessage != null && errorMessage.isNotEmpty
            ? errorMessage
            : 'Something went wrong. Please try again.',
      );
    }

    return body;
  }

  static Future<List<dynamic>> _handleListResponse(
    http.Response response,
  ) async {
    List<dynamic> list = [];

    if (response.body.isNotEmpty) {
      try {
        final decoded = jsonDecode(response.body);
        if (decoded is List) {
          list = decoded;
        } else if (decoded is Map && decoded['items'] is List) {
          list = decoded['items'] as List<dynamic>;
        }
      } catch (_) {
        list = [];
      }
    }

    if (response.statusCode < 200 || response.statusCode >= 300) {
      if (response.statusCode == 401) {
        onUnauthorizedSession?.call();
        throw Exception('Session expired. Please log in again.');
      }
      throw Exception('Something went wrong. Please try again.');
    }

    return list;
  }

  // ============================================================
  // REGISTER
  // ============================================================

  static Future<Map<String, dynamic>> register({
    required String username,
    required String email,
    required String password,
    required String firstName,
    required String lastName,
  }) async {
    return _guard(() async {
      final response = await http
          .post(
            Uri.parse('$baseUrl/auth/register'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({
              'username': username,
              'email': email,
              'password': password,
              'first_name': firstName,
              'last_name': lastName,
            }),
          )
          .timeout(AppConstants.requestTimeout);

      return _handleResponse(response);
    });
  }

  // ============================================================
  // VERIFY EMAIL
  // ============================================================

  static Future<Map<String, dynamic>> verifyEmail({
    required String email,
    required String otp,
  }) async {
    return _guard(() async {
      final response = await http
          .post(
            Uri.parse('$baseUrl/auth/verify-email'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({'email': email, 'otp': otp}),
          )
          .timeout(AppConstants.requestTimeout);

      return _handleResponse(response);
    });
  }

  // ============================================================
  // RESEND VERIFICATION
  // ============================================================

  static Future<Map<String, dynamic>> resendVerification({
    required String email,
  }) async {
    return _guard(() async {
      final response = await http
          .post(
            Uri.parse('$baseUrl/auth/resend-verification'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({'email': email}),
          )
          .timeout(AppConstants.requestTimeout);

      return _handleResponse(response);
    });
  }

  // ============================================================
  // EMAIL LOGIN
  // ============================================================

  static Future<Map<String, dynamic>> login({
    required String email,
    required String password,
  }) async {
    return _guard(() async {
      final response = await http
          .post(
            Uri.parse('$baseUrl/auth/login'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({'email': email, 'password': password}),
          )
          .timeout(AppConstants.requestTimeout);

      return _handleResponse(response);
    });
  }

  // ============================================================
  // GOOGLE / GITHUB FIREBASE LOGIN
  // ============================================================

  static Future<Map<String, dynamic>> socialLogin(
    String firebaseIdToken,
  ) async {
    return _guard(() async {
      final response = await http
          .post(
            Uri.parse('$baseUrl/auth/social-login'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({'id_token': firebaseIdToken}),
          )
          .timeout(AppConstants.requestTimeout);

      if (response.statusCode < 200 || response.statusCode >= 300) {
        debugPrint(
          '[ApiClient] social-login failed with status ${response.statusCode}: ${response.body}',
        );
        String errorMessage =
            'Backend login failed (HTTP ${response.statusCode})';
        try {
          final decoded = jsonDecode(response.body);
          if (decoded is Map && decoded.containsKey('detail')) {
            errorMessage = '${decoded['detail']} (HTTP ${response.statusCode})';
          }
        } catch (_) {}
        throw Exception(errorMessage);
      }

      return _handleResponse(response);
    });
  }

  // ============================================================
  // LOGOUT
  // ============================================================

  static Future<Map<String, dynamic>> logout(String refreshToken) async {
    try {
      final response = await http
          .post(
            Uri.parse('$baseUrl/auth/logout'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({'refresh_token': refreshToken}),
          )
          .timeout(const Duration(seconds: 4));

      return _handleResponse(response);
    } catch (_) {
      return {'message': 'Logged out locally.'};
    }
  }

  // ============================================================
  // CURRENT USER & ROLE
  // ============================================================

  static Future<Map<String, dynamic>> me(String accessToken) async {
    return _guard(() async {
      final response = await http
          .get(
            Uri.parse('$baseUrl/auth/me'),
            headers: {
              'Authorization': 'Bearer $accessToken',
              'Accept': 'application/json',
            },
          )
          .timeout(AppConstants.requestTimeout);

      return _handleResponse(response);
    });
  }

  static Future<Map<String, dynamic>> updateRole({
    required String accessToken,
    required String role,
  }) async {
    final response = await http
        .patch(
          Uri.parse('$baseUrl/users/me/role'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode({'role': role}),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> updateProfile({
    required String accessToken,
    String? firstName,
    String? lastName,
    String? username,
    String? bio,
    String? avatarUrl,
    String? country,
    String? dateOfBirth,
    String? dobSource,
    String? instagramUrl,
    String? linkedinUrl,
  }) async {
    final response = await http
        .patch(
          Uri.parse('$baseUrl/users/me'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode({
            'first_name': ?firstName,
            'last_name': ?lastName,
            'username': ?username,
            'bio': ?bio,
            'avatar_url': ?avatarUrl,
            'country': ?country,
            'date_of_birth': ?dateOfBirth,
            'dob_source': ?dobSource,
            'instagram_url': ?instagramUrl,
            'linkedin_url': ?linkedinUrl,
          }),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> applyEducatorApplication({
    required String accessToken,
    required String requestedRole,
    required String dateOfBirth,
    required String institutionName,
    required String designation,
    required String subjectExpertise,
    String? institutionId,
    String? departmentId,
    String? bio,
    String? supervisorEmail,
    bool consent = true,
    String documentType = 'FACULTY_ID_CARD',
    List<int>? documentBytes,
    String? documentFilename,
  }) async {
    final uri = Uri.parse('$baseUrl/educator-applications');
    if (documentBytes != null && documentBytes.isNotEmpty) {
      final request = http.MultipartRequest('POST', uri);
      request.headers['Authorization'] = 'Bearer $accessToken';
      request.headers['Accept'] = 'application/json';
      request.fields['requested_role'] = requestedRole;
      request.fields['date_of_birth'] = dateOfBirth;
      request.fields['institution_name'] = institutionName;
      request.fields['designation'] = designation;
      request.fields['subject_expertise'] = subjectExpertise;
      request.fields['consent'] = consent ? 'true' : 'false';
      request.fields['document_type'] = documentType;
      if (institutionId != null && institutionId.isNotEmpty) {
        request.fields['institution_id'] = institutionId;
      }
      if (departmentId != null && departmentId.isNotEmpty) {
        request.fields['department_id'] = departmentId;
      }
      if (bio != null && bio.isNotEmpty) request.fields['bio'] = bio;
      if (supervisorEmail != null && supervisorEmail.isNotEmpty) {
        request.fields['supervisor_email'] = supervisorEmail;
      }
      request.files.add(
        http.MultipartFile.fromBytes(
          'file',
          documentBytes,
          filename: documentFilename ?? 'document.jpg',
        ),
      );
      final streamed = await request.send().timeout(AppConstants.requestTimeout);
      final response = await http.Response.fromStream(streamed);
      return _handleResponse(response);
    }

    final response = await http
        .post(
          uri,
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode({
            'requested_role': requestedRole,
            'date_of_birth': dateOfBirth,
            'institution_name': institutionName,
            'designation': designation,
            'subject_expertise': subjectExpertise,
            'consent': consent,
            'document_type': documentType,
            if (institutionId != null && institutionId.isNotEmpty)
              'institution_id': institutionId,
            if (departmentId != null && departmentId.isNotEmpty)
              'department_id': departmentId,
            if (bio != null && bio.isNotEmpty) 'bio': bio,
            if (supervisorEmail != null && supervisorEmail.isNotEmpty)
              'supervisor_email': supervisorEmail,
          }),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> provideMoreEducatorInfo({
    required String accessToken,
    required String applicationId,
    String? message,
    List<int>? fileBytes,
    String? filename,
    String documentType = 'FACULTY_ID_CARD',
  }) async {
    final uri = Uri.parse('$baseUrl/educator-applications/$applicationId/provide-info');
    if (fileBytes != null && fileBytes.isNotEmpty) {
      final request = http.MultipartRequest('POST', uri);
      request.headers['Authorization'] = 'Bearer $accessToken';
      request.headers['Accept'] = 'application/json';
      if (message != null && message.isNotEmpty) {
        request.fields['message'] = message;
      }
      request.fields['document_type'] = documentType;
      request.files.add(
        http.MultipartFile.fromBytes('file', fileBytes, filename: filename ?? 'document.jpg'),
      );
      final streamed = await request.send().timeout(AppConstants.requestTimeout);
      final response = await http.Response.fromStream(streamed);
      return _handleResponse(response);
    }

    final response = await http
        .post(
          uri,
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode({
            'message': ?message,
            'document_type': documentType,
          }),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> requestMoreEducatorInfo({
    required String accessToken,
    required String applicationId,
    required String message,
  }) async {
    final response = await http
        .post(
          Uri.parse('$baseUrl/admin/educator-applications/$applicationId/request-info'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode({'message': message}),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> uploadEducatorDocument({
    required String accessToken,
    required String applicationId,
    required List<int> fileBytes,
    required String filename,
    String documentType = 'AADHAAR_MASKED',
  }) async {
    final uri = Uri.parse('$baseUrl/educator-applications/$applicationId/documents');
    final request = http.MultipartRequest('POST', uri);
    request.headers['Authorization'] = 'Bearer $accessToken';
    request.headers['Accept'] = 'application/json';
    request.fields['document_type'] = documentType;
    request.files.add(
      http.MultipartFile.fromBytes('file', fileBytes, filename: filename),
    );
    final streamed = await request.send().timeout(AppConstants.requestTimeout);
    final response = await http.Response.fromStream(streamed);
    return _handleResponse(response);
  }

  static Future<List<dynamic>> getEducatorDocuments({
    required String accessToken,
    required String applicationId,
  }) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/educator-applications/$applicationId/documents'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<void> deleteEducatorDocument({
    required String accessToken,
    required String applicationId,
    required String documentId,
  }) async {
    final response = await http
        .delete(
          Uri.parse('$baseUrl/educator-applications/$applicationId/documents/$documentId'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    if (response.statusCode != 204 && response.statusCode != 200) {
      _handleResponse(response);
    }
  }

  static Future<Map<String, dynamic>> getAdminDocumentSignedUrl({
    required String accessToken,
    required String applicationId,
    required String documentId,
  }) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/admin/educator-applications/$applicationId/documents/$documentId/url'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> purgeAdminExpiredDocuments({
    required String accessToken,
  }) async {
    final response = await http
        .post(
          Uri.parse('$baseUrl/admin/maintenance/purge-documents'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>?> getMyEducatorApplication({
    required String accessToken,
  }) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/educator-applications/me'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    if (response.body.isEmpty || response.body.trim() == 'null') return null;
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> cancelMyEducatorApplication({
    required String accessToken,
  }) async {
    final response = await http
        .post(
          Uri.parse('$baseUrl/educator-applications/me/cancel'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<List<dynamic>> getAdminEducatorApplications({
    required String accessToken,
    String? status,
  }) async {
    final query = status != null ? '?status=$status' : '';
    final response = await http
        .get(
          Uri.parse('$baseUrl/admin/educator-applications$query'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<Map<String, dynamic>> approveEducatorApplication({
    required String accessToken,
    required String applicationId,
  }) async {
    final response = await http
        .post(
          Uri.parse('$baseUrl/admin/educator-applications/$applicationId/approve'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> rejectEducatorApplication({
    required String accessToken,
    required String applicationId,
    String? adminNote,
  }) async {
    final response = await http
        .post(
          Uri.parse('$baseUrl/admin/educator-applications/$applicationId/reject'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode({
            if (adminNote != null && adminNote.isNotEmpty) 'admin_note': adminNote,
          }),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<List<dynamic>> getMyBadges(String accessToken) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/users/me/badges'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<List<dynamic>> getAllBadges(String accessToken) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/badges'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<Map<String, dynamic>> updateMyRole(
    String role, {
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    return updateRole(accessToken: token, role: role);
  }

  static Future<Map<String, dynamic>> getExecutorStatus({
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http
        .get(
          Uri.parse('$baseUrl/problems/executor-status'),
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  // ============================================================
  // REFRESH
  // ============================================================

  static Future<Map<String, dynamic>> refresh(String refreshToken) async {
    final response = await http
        .post(
          Uri.parse('$baseUrl/auth/refresh'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({'refresh_token': refreshToken}),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  // ============================================================
  // DASHBOARDS
  // ============================================================

  static Future<Map<String, dynamic>> getStudentDashboard(
    String accessToken,
  ) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/dashboard/student'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>?> getContinueLearning(
    String accessToken,
  ) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/dashboard/continue-learning'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    if (response.statusCode == 204 || response.body.isEmpty) {
      return null;
    }

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getStudentMetrics(
    String accessToken,
  ) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/dashboard/metrics'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getTeacherDashboard(
    String accessToken,
  ) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/dashboard/teacher'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  // ============================================================
  // TEACHERS
  // ============================================================

  static Future<List<dynamic>> getTeachers({
    required String accessToken,
    String? query,
  }) async {
    final uri = Uri.parse(
      query != null && query.trim().isNotEmpty
          ? '$baseUrl/teachers?q=${Uri.encodeComponent(query.trim())}'
          : '$baseUrl/teachers',
    );

    final response = await http
        .get(
          uri,
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<Map<String, dynamic>> getMyTeacher(
    String accessToken,
  ) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/teachers/my-teacher'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getTeacherProfile({
    required String accessToken,
    required String teacherId,
  }) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/teachers/$teacherId'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> selectTeacher({
    required String accessToken,
    required String teacherId,
  }) async {
    final response = await http
        .post(
          Uri.parse('$baseUrl/teachers/$teacherId/select'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> registerEducator({
    required String accessToken,
    required String institutionName,
    required String designation,
    required String subjectExpertise,
    required String dateOfBirth,
    String? supervisorEmail,
    String? bio,
  }) async {
    final response = await http
        .post(
          Uri.parse('$baseUrl/teachers/register-educator'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode({
            'institution_name': institutionName,
            'designation': designation,
            'subject_expertise': subjectExpertise,
            'date_of_birth': dateOfBirth,
            if (supervisorEmail != null && supervisorEmail.isNotEmpty)
              'supervisor_email': supervisorEmail,
            if (bio != null && bio.isNotEmpty) 'professional_bio': bio,
          }),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<List<dynamic>> getTARequests({
    required String accessToken,
  }) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/teachers/ta-requests'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<Map<String, dynamic>> respondToTARequest({
    required String accessToken,
    required String requestId,
    required String action, // APPROVE | REJECT
  }) async {
    final response = await http
        .post(
          Uri.parse('$baseUrl/teachers/ta-requests/$requestId/respond'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode({'action': action}),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> joinClass({
    required String accessToken,
    required String classCode,
  }) async {
    final response = await http
        .post(
          Uri.parse('$baseUrl/teachers/join-class'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode({
            'class_code': classCode,
          }),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  // ============================================================
  // COURSES & LESSONS
  // ============================================================

  static Future<List<dynamic>> getCourses({String? accessToken}) async {
    final headers = <String, String>{
      'Accept': 'application/json',
    };
    if (accessToken != null && accessToken.isNotEmpty) {
      headers['Authorization'] = 'Bearer $accessToken';
    }

    final response = await http
        .get(
          Uri.parse('$baseUrl/courses'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<Map<String, dynamic>> getCourseDetail({
    required String slug,
    String? accessToken,
  }) async {
    final headers = <String, String>{
      'Accept': 'application/json',
    };
    if (accessToken != null && accessToken.isNotEmpty) {
      headers['Authorization'] = 'Bearer $accessToken';
    }

    final response = await http
        .get(
          Uri.parse('$baseUrl/courses/$slug'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> enrollInCourse({
    required String accessToken,
    required String slug,
  }) async {
    final response = await http
        .post(
          Uri.parse('$baseUrl/courses/$slug/enroll'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getCourseProgress({
    required String accessToken,
    required String slug,
  }) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/courses/$slug/progress'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<List<dynamic>> getMyAllProgress({
    required String accessToken,
  }) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/courses/my-progress'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<Map<String, dynamic>> completeLesson({
    String? accessToken,
    required String lessonId,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .post(
          Uri.parse('$baseUrl/lessons/$lessonId/complete'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> recordLessonAccess({
    required String accessToken,
    required String lessonId,
  }) async {
    final response = await http
        .post(
          Uri.parse('$baseUrl/lessons/$lessonId/access'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  // ============================================================
  // CODING PROBLEMS & JUDGE EXECUTION
  // ============================================================

  static Future<Map<String, dynamic>> getProblemForLesson({
    required String accessToken,
    required String lessonSlug,
  }) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/problems/lesson/$lessonSlug'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> runProblemTrial({
    required String accessToken,
    required String problemId,
    required String code,
    required String language,
  }) async {
    final response = await http
        .post(
          Uri.parse('$baseUrl/problems/$problemId/run'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode({
            'code': code,
            'language': language,
          }),
        )
        .timeout(const Duration(seconds: 20));

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> submitProblemSolution({
    required String accessToken,
    required String problemId,
    required String code,
    required String language,
  }) async {
    final response = await http
        .post(
          Uri.parse('$baseUrl/problems/$problemId/submit'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode({
            'code': code,
            'language': language,
          }),
        )
        .timeout(const Duration(seconds: 30));

    return _handleResponse(response);
  }

  static Future<List<dynamic>> getProblemSubmissions({
    required String accessToken,
    required String problemId,
  }) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/problems/$problemId/submissions'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  // ============================================================
  // TEACHER ANALYTICS & ASSIGNMENTS
  // ============================================================

  static Future<Map<String, dynamic>> getTeacherAnalyticsOverview({
    required String accessToken,
  }) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/teachers/analytics/overview'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<List<dynamic>> getTeacherAnalyticsStudents({
    required String accessToken,
  }) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/teachers/analytics/students'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<List<dynamic>> getTeacherAnalyticsBottlenecks({
    required String accessToken,
  }) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/teachers/analytics/bottlenecks'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<List<dynamic>> getTeacherAnalyticsConcepts({
    required String accessToken,
  }) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/teachers/analytics/concepts'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<List<dynamic>> createTeacherAssignment({
    required String accessToken,
    required List<String> studentIds,
    required String lessonId,
    DateTime? dueDate,
    String? notes,
  }) async {
    final response = await http
        .post(
          Uri.parse('$baseUrl/teachers/assignments'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode({
            'student_ids': studentIds,
            'lesson_id': lessonId,
            'due_date': ?dueDate?.toUtc().toIso8601String(),
            'notes': ?notes,
          }),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<List<dynamic>> getTeacherAssignments({
    required String accessToken,
  }) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/teachers/assignments'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<List<dynamic>> getStudentAssignments({
    required String accessToken,
  }) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/dashboard/assignments'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  // ============================================================
  // AI MENTORSHIP & TUTOR
  // ============================================================

  static Future<Map<String, dynamic>> getAIStatus({
    required String accessToken,
  }) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/ai/status'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getAIHint({
    required String accessToken,
    required String lessonId,
    required int hintLevel,
    Map<String, dynamic>? visualizationState,
    String? code,
    String? errorInfo,
  }) async {
    final response = await http
        .post(
          Uri.parse('$baseUrl/ai/hint'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode({
            'lesson_id': lessonId,
            'hint_level': hintLevel,
            'visualization_state': ?visualizationState,
            'code': ?code,
            'error_info': ?errorInfo,
          }),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> explainAIError({
    required String accessToken,
    required String submissionId,
  }) async {
    final response = await http
        .post(
          Uri.parse('$baseUrl/ai/explain'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode({'submission_id': submissionId}),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getAIRecommendations({
    required String accessToken,
  }) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/ai/recommend'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  // ============================================================
  // EDUCATOR STUDIO - CUSTOM PROBLEMS
  // ============================================================

  static Future<Map<String, dynamic>> createCustomProblem({
    String? accessToken,
    required String title,
    required String description,
    String? starterCode,
    String? starterCodePython,
    String? starterCodeJava,
    String? starterCodeCpp,
    required List<Map<String, dynamic>> testCases,
    String visibility = 'CLASS_ONLY',
    List<String>? notifyTeamIds,
    String? institutionId,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final bodyData = <String, dynamic>{
      'title': title,
      'description': description,
      'starter_code': starterCode ?? starterCodePython ?? '',
      'starter_code_python': starterCodePython ?? starterCode ?? '',
      'starter_code_java': starterCodeJava ?? '',
      'starter_code_cpp': starterCodeCpp ?? '',
      'test_cases': testCases,
      'visibility': visibility,
    };
    if (notifyTeamIds != null) bodyData['notify_team_ids'] = notifyTeamIds;
    if (institutionId != null) bodyData['institution_id'] = institutionId;

    final response = await http
        .post(
          Uri.parse('$baseUrl/teachers/custom-problems'),
          headers: headers,
          body: jsonEncode(bodyData),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> generateStarterTemplates({
    String? accessToken,
    required String code,
    String language = 'python',
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .post(
          Uri.parse('$baseUrl/teachers/custom-problems/generate-templates'),
          headers: headers,
          body: jsonEncode({
            'code': code,
            'language': language,
          }),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<List<dynamic>> getTeacherCustomProblems({
    String? accessToken,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .get(
          Uri.parse('$baseUrl/teachers/custom-problems'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<Map<String, dynamic>> getCustomProblemById({
    String? accessToken,
    required String problemId,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .get(
          Uri.parse('$baseUrl/teachers/custom-problems/$problemId'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getCustomProblemStats({
    String? accessToken,
    required String problemId,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .get(
          Uri.parse('$baseUrl/teachers/custom-problems/$problemId/stats'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  // ============================================================
  // KAHOOT-STYLE LIVE QUIZZES
  // ============================================================

  static Future<Map<String, dynamic>> createQuiz({
    String? accessToken,
    required String title,
    String description = '',
    String visibility = 'CLASS_ONLY',
    int timePerQuestion = 30,
    String scoringMode = 'FLAT',
    int? timeLimitSeconds,
    double minMultiplier = 0.5,
    double decay = 0.5,
    List<String>? notifyTeamIds,
    String? institutionId,
    required List<Map<String, dynamic>> questions,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final bodyData = <String, dynamic>{
      'title': title,
      'description': description,
      'visibility': visibility,
      'time_per_question_seconds': timePerQuestion,
      'scoring_mode': scoringMode,
      'min_multiplier': minMultiplier,
      'decay': decay,
      'questions': questions,
    };
    if (timeLimitSeconds != null) {
      bodyData['time_limit_seconds'] = timeLimitSeconds;
    }
    if (notifyTeamIds != null) {
      bodyData['notify_team_ids'] = notifyTeamIds;
    }
    if (institutionId != null) {
      bodyData['institution_id'] = institutionId;
    }

    final response = await http
        .post(
          Uri.parse('$baseUrl/quizzes'),
          headers: headers,
          body: jsonEncode(bodyData),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<List<dynamic>> getTeacherQuizzes({
    String? accessToken,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .get(
          Uri.parse('$baseUrl/quizzes/teacher'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<List<dynamic>> getPublicQuizzes({
    String? accessToken,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .get(
          Uri.parse('$baseUrl/quizzes/public'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<List<dynamic>> getClassQuizzes({
    String? accessToken,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .get(
          Uri.parse('$baseUrl/quizzes/class'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<Map<String, dynamic>> getQuizDetails({
    String? accessToken,
    required String quizId,
    bool isPlaying = false,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .get(
          Uri.parse('$baseUrl/quizzes/$quizId?play=$isPlaying'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> submitQuizAttempt({
    String? accessToken,
    required String quizId,
    required List<Map<String, dynamic>> answers,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .post(
          Uri.parse('$baseUrl/quizzes/$quizId/submit'),
          headers: headers,
          body: jsonEncode({'answers': answers}),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<List<dynamic>> getQuizLeaderboard({
    String? accessToken,
    required String quizId,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .get(
          Uri.parse('$baseUrl/quizzes/$quizId/leaderboard'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<Map<String, dynamic>> getQuizStats({
    String? accessToken,
    required String quizId,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .get(
          Uri.parse('$baseUrl/quizzes/$quizId/stats'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  // ============================================================
  // NOTIFICATIONS
  // ============================================================

  static Future<Map<String, dynamic>> getNotifications({
    String? accessToken,
    int limit = 50,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .get(
          Uri.parse('$baseUrl/notifications?limit=$limit'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> markNotificationRead({
    String? accessToken,
    required String notificationId,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .patch(
          Uri.parse('$baseUrl/notifications/$notificationId/read'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> markAllNotificationsRead({
    String? accessToken,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .patch(
          Uri.parse('$baseUrl/notifications/read-all'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  // ============================================================
  // STUDENT MENTOR PROBLEMS & TEACHER PROFILE ASSETS
  // ============================================================

  static Future<List<dynamic>> getMentorCustomProblems({
    String? accessToken,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .get(
          Uri.parse('$baseUrl/students/me/mentor-problems'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<List<dynamic>> getTeacherPublishedCustomProblems({
    String? accessToken,
    required String teacherId,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .get(
          Uri.parse('$baseUrl/teachers/$teacherId/custom-problems'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<List<dynamic>> getTeacherPublishedQuizzes({
    String? accessToken,
    required String teacherId,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .get(
          Uri.parse('$baseUrl/teachers/$teacherId/quizzes'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  // ============================================================
  // MENTORSHIP & CLASSROOM CAPACITY (PHASE 1)
  // ============================================================

  static Future<Map<String, dynamic>> sendMentorshipRequest({
    required String accessToken,
    String? teacherId,
    String? classCode,
    String? message,
  }) async {
    final Map<String, dynamic> payload = {};
    if (teacherId != null) payload['teacher_id'] = teacherId;
    if (classCode != null) payload['class_code'] = classCode;
    if (message != null) payload['message'] = message;

    final response = await http
        .post(
          Uri.parse('$baseUrl/mentorship/requests'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode(payload),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<List<dynamic>> getMyMentorshipRequests({
    required String accessToken,
  }) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/mentorship/requests/me'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<List<dynamic>> getTeacherMentorshipRequests({
    required String accessToken,
    String? status,
  }) async {
    final uri = Uri.parse('$baseUrl/teachers/me/mentorship-requests').replace(
      queryParameters: {
        if (status != null && status.isNotEmpty) 'status': status,
      },
    );
    final response = await http
        .get(
          uri,
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<Map<String, dynamic>> approveMentorshipRequest({
    required String accessToken,
    required String requestId,
  }) async {
    final response = await http
        .post(
          Uri.parse(
              '$baseUrl/teachers/me/mentorship-requests/$requestId/approve'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> rejectMentorshipRequest({
    required String accessToken,
    required String requestId,
  }) async {
    final response = await http
        .post(
          Uri.parse(
              '$baseUrl/teachers/me/mentorship-requests/$requestId/reject'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getClassroomSettings({
    required String accessToken,
  }) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/teachers/me/classroom-settings'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> updateClassroomSettings({
    required String accessToken,
    int? maxStudents,
    bool? isAcceptingRequests,
  }) async {
    final Map<String, dynamic> payload = {};
    if (maxStudents != null) payload['max_students'] = maxStudents;
    if (isAcceptingRequests != null) {
      payload['is_accepting_requests'] = isAcceptingRequests;
    }

    final response = await http
        .patch(
          Uri.parse('$baseUrl/teachers/me/classroom-settings'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode(payload),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<List<dynamic>> getMyMentors({
    required String accessToken,
  }) async {
    final response = await http
        .get(
          Uri.parse('$baseUrl/teachers/my-mentors'),
          headers: {
            'Authorization': 'Bearer $accessToken',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<List<dynamic>> getProfessorsDirectory({
    String? accessToken,
    String? searchQuery,
  }) async {
    final uri = Uri.parse('$baseUrl/professors').replace(
      queryParameters: {
        if (searchQuery != null && searchQuery.isNotEmpty) 'q': searchQuery,
      },
    );
    final headers = <String, String>{
      'Accept': 'application/json',
      if (accessToken != null && accessToken.isNotEmpty)
        'Authorization': 'Bearer $accessToken',
    };
    final response = await http
        .get(
          uri,
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  // --- Feedback & Ratings APIs ---

  static Future<Map<String, dynamic>> submitLessonFeedback({
    required String lessonId,
    required int rating,
    String? comment,
    String? accessToken,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .post(
          Uri.parse('$baseUrl/lessons/$lessonId/feedback'),
          headers: headers,
          body: jsonEncode({
            'rating': rating,
            if (comment != null && comment.isNotEmpty) 'comment': comment,
          }),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getLessonFeedbackSummary({
    required String lessonId,
    String? accessToken,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .get(
          Uri.parse('$baseUrl/lessons/$lessonId/feedback/summary'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> submitProblemFeedback({
    required String problemId,
    required String problemKind,
    required int rating,
    String? comment,
    String? accessToken,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .post(
          Uri.parse('$baseUrl/problems/$problemId/feedback'),
          headers: headers,
          body: jsonEncode({
            'problem_kind': problemKind,
            'rating': rating,
            if (comment != null && comment.isNotEmpty) 'comment': comment,
          }),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getProblemFeedbackSummary({
    required String problemId,
    String problemKind = 'course',
    String? accessToken,
  }) async {
    final uri = Uri.parse('$baseUrl/problems/$problemId/feedback/summary').replace(
      queryParameters: {'problem_kind': problemKind},
    );
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .get(
          uri,
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> submitProfessorRating({
    required String teacherId,
    required int rating,
    String? comment,
    required String accessToken,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .post(
          Uri.parse('$baseUrl/professors/$teacherId/rate'),
          headers: headers,
          body: jsonEncode({
            'rating': rating,
            if (comment != null && comment.isNotEmpty) 'comment': comment,
          }),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getProfessorRatingsSummary({
    required String teacherId,
    String? accessToken,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .get(
          Uri.parse('$baseUrl/professors/$teacherId/ratings'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  // ============================================================
  // ADMIN FACULTY VERIFICATION GATE
  // ============================================================

  static Future<List<dynamic>> getPendingEducators({
    String? accessToken,
    bool includeAll = false,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .get(
          Uri.parse('$baseUrl/admin/educators/pending?include_all=$includeAll'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleListResponse(response);
  }

  static Future<Map<String, dynamic>> verifyEducator({
    required String educatorId,
    String? accessToken,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .post(
          Uri.parse('$baseUrl/admin/educators/$educatorId/verify'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> revokeEducator({
    required String educatorId,
    String? accessToken,
  }) async {
    final headers = await _authHeaders(token: accessToken);
    final response = await http
        .post(
          Uri.parse('$baseUrl/admin/educators/$educatorId/revoke'),
          headers: headers,
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  // ============================================================
  // ADMIN DASHBOARD UPGRADE (PART 1 & 2)
  // ============================================================

  static Future<Map<String, dynamic>> getAdminOverview({
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http
        .get(
          Uri.parse('$baseUrl/admin/overview'),
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getAdminEducatorApplicationsPaginated({
    String? accessToken,
    String? status,
    String? q,
    int page = 1,
    int pageSize = 20,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final queryParams = <String, String>{
      'page': page.toString(),
      'page_size': pageSize.toString(),
    };
    if (status != null && status.isNotEmpty && status.toUpperCase() != 'ALL') {
      queryParams['status'] = status.toUpperCase();
    }
    if (q != null && q.trim().length >= 2) {
      queryParams['q'] = q.trim();
    }
    final uri = Uri.parse('$baseUrl/admin/educator-applications')
        .replace(queryParameters: queryParams);
    final response = await http
        .get(
          uri,
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getAdminEducators({
    String? accessToken,
    String? status,
    String? q,
    String? sort,
    int page = 1,
    int pageSize = 20,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final queryParams = <String, String>{
      'page': page.toString(),
      'page_size': pageSize.toString(),
    };
    if (status != null && status.isNotEmpty && status.toLowerCase() != 'all') {
      queryParams['status'] = status.toLowerCase();
    }
    if (q != null && q.trim().length >= 2) {
      queryParams['q'] = q.trim();
    }
    if (sort != null && sort.isNotEmpty) {
      queryParams['sort'] = sort;
    }
    final uri = Uri.parse('$baseUrl/admin/educators')
        .replace(queryParameters: queryParams);
    final response = await http
        .get(
          uri,
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getAdminEducatorDetail({
    required String teacherId,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http
        .get(
          Uri.parse('$baseUrl/admin/educators/$teacherId'),
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getAdminFacultyDocumentSignedUrl({
    required String teacherId,
    required String documentId,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http
        .get(
          Uri.parse('$baseUrl/admin/educators/$teacherId/documents/$documentId/url'),
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> removeAdminFaculty({
    required String teacherId,
    required String reason,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http
        .post(
          Uri.parse('$baseUrl/admin/educators/$teacherId/remove'),
          headers: {
            'Authorization': 'Bearer $token',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode({'reason': reason}),
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getAdminUsers({
    String? role,
    String? status,
    String? institutionId,
    String? q,
    int page = 1,
    int pageSize = 20,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final queryParams = <String, String>{
      'page': page.toString(),
      'page_size': pageSize.toString(),
    };
    if (role != null && role.isNotEmpty && role.toUpperCase() != 'ALL') {
      queryParams['role'] = role.toUpperCase();
    }
    if (status != null && status.isNotEmpty && status.toUpperCase() != 'ALL') {
      queryParams['status'] = status.toUpperCase();
    }
    if (institutionId != null && institutionId.isNotEmpty) {
      queryParams['institution_id'] = institutionId;
    }
    if (q != null && q.trim().length >= 2) {
      queryParams['q'] = q.trim();
    }
    final uri = Uri.parse('$baseUrl/admin/users')
        .replace(queryParameters: queryParams);
    final response = await http
        .get(
          uri,
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getAdminAuditLog({
    int page = 1,
    int pageSize = 20,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final uri = Uri.parse('$baseUrl/admin/audit-log').replace(
      queryParameters: {
        'page': page.toString(),
        'page_size': pageSize.toString(),
      },
    );
    final response = await http
        .get(
          uri,
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getAdminProfile({
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http
        .get(
          Uri.parse('$baseUrl/admin/me'),
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);

    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> updateAdminProfileName({
    required String displayName,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final parts = displayName.trim().split(' ');
    final firstName = parts.first;
    final lastName = parts.length > 1 ? parts.sublist(1).join(' ') : '';
    return updateProfile(
      accessToken: token,
      firstName: firstName,
      lastName: lastName,
    );
  }

  // ============================================================
  // TEAMS SYSTEM: PUBLIC & PRIVATE TEAMS (PART A & B)
  // ============================================================

  static Future<List<dynamic>> getMyTeams({String? accessToken}) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http
        .get(
          Uri.parse('$baseUrl/teams/mine'),
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);
    return _handleListResponse(response);
  }

  static Future<Map<String, dynamic>> getTeamDetail({
    required String teamId,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http
        .get(
          Uri.parse('$baseUrl/teams/$teamId'),
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> createTeam({
    required String name,
    String? description,
    String? subject,
    required String visibility,
    int? capacity,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final body = <String, dynamic>{
      'name': name,
      'visibility': visibility,
    };
    if (description != null && description.isNotEmpty) {
      body['description'] = description;
    }
    if (subject != null && subject.isNotEmpty) {
      body['subject'] = subject;
    }
    if (visibility == 'PRIVATE' && capacity != null) {
      body['capacity'] = capacity;
    }

    final response = await http
        .post(
          Uri.parse('$baseUrl/teams'),
          headers: {
            'Authorization': 'Bearer $token',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode(body),
        )
        .timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> updateTeam({
    required String teamId,
    String? name,
    String? description,
    String? subject,
    int? capacity,
    bool? acceptingRequests,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final body = <String, dynamic>{};
    if (name != null) body['name'] = name;
    if (description != null) body['description'] = description;
    if (subject != null) body['subject'] = subject;
    if (capacity != null) body['capacity'] = capacity;
    if (acceptingRequests != null) body['accepting_requests'] = acceptingRequests;

    final response = await http
        .patch(
          Uri.parse('$baseUrl/teams/$teamId'),
          headers: {
            'Authorization': 'Bearer $token',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode(body),
        )
        .timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> regenerateTeamCode({
    required String teamId,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http
        .post(
          Uri.parse('$baseUrl/teams/$teamId/regenerate-code'),
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> archiveTeam({
    required String teamId,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http
        .post(
          Uri.parse('$baseUrl/teams/$teamId/archive'),
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> approveTeamJoinRequest({
    required String teamId,
    required String requestId,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http
        .post(
          Uri.parse('$baseUrl/teams/$teamId/requests/$requestId/approve'),
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> rejectTeamJoinRequest({
    required String teamId,
    required String requestId,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http
        .post(
          Uri.parse('$baseUrl/teams/$teamId/requests/$requestId/reject'),
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> removeTeamMember({
    required String teamId,
    required String studentId,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http
        .delete(
          Uri.parse('$baseUrl/teams/$teamId/members/$studentId'),
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> postTeamAnnouncement({
    required String teamId,
    required String title,
    required String message,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http
        .post(
          Uri.parse('$baseUrl/teams/$teamId/announcements'),
          headers: {
            'Authorization': 'Bearer $token',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode({
            'title': title,
            'message': message,
          }),
        )
        .timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<List<dynamic>> getTeamAnnouncements({
    required String teamId,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http
        .get(
          Uri.parse('$baseUrl/teams/$teamId/announcements'),
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);
    return _handleListResponse(response);
  }

  static Future<List<dynamic>> discoverPublicTeams({
    String? query,
    String? subject,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final qParams = <String, String>{};
    if (query != null && query.isNotEmpty) qParams['q'] = query;
    if (subject != null && subject.isNotEmpty) qParams['subject'] = subject;

    final uri = Uri.parse('$baseUrl/teams/discover').replace(
      queryParameters: qParams.isNotEmpty ? qParams : null,
    );
    final response = await http
        .get(
          uri,
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);
    return _handleListResponse(response);
  }

  static Future<Map<String, dynamic>> joinPublicTeam({
    required String teamId,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http
        .post(
          Uri.parse('$baseUrl/teams/$teamId/join'),
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> joinTeamByCode({
    required String code,
    String? message,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final body = <String, dynamic>{
      'code': code.trim().toUpperCase(),
    };
    if (message != null && message.trim().isNotEmpty) {
      body['message'] = message.trim();
    }

    final response = await http
        .post(
          Uri.parse('$baseUrl/teams/join-by-code'),
          headers: {
            'Authorization': 'Bearer $token',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode(body),
        )
        .timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> leaveTeam({
    required String teamId,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http
        .post(
          Uri.parse('$baseUrl/teams/$teamId/leave'),
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<List<dynamic>> getStudentJoinedTeams({
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http
        .get(
          Uri.parse('$baseUrl/teams/joined'),
          headers: {
            'Authorization': 'Bearer $token',
            'Accept': 'application/json',
          },
        )
        .timeout(AppConstants.requestTimeout);
    return _handleListResponse(response);
  }

  // ==========================================
  // University & Institution Network
  // ==========================================

  static Future<List<dynamic>> getInstitutions({
    String? query,
    int page = 1,
    int pageSize = 50,
  }) async {
    final queryParams = <String, String>{
      'page': page.toString(),
      'page_size': pageSize.toString(),
    };
    if (query != null && query.trim().isNotEmpty) {
      queryParams['q'] = query.trim();
    }
    final uri = Uri.parse('$baseUrl/institutions').replace(queryParameters: queryParams);
    final response = await http.get(
      uri,
      headers: {
        'Accept': 'application/json',
      },
    ).timeout(AppConstants.requestTimeout);
    return _handleListResponse(response);
  }

  static Future<List<dynamic>> getUniversities({String? query}) async {
    final queryParams = <String, String>{};
    if (query != null && query.trim().isNotEmpty) {
      queryParams['q'] = query.trim();
    }
    final uri = Uri.parse('$baseUrl/universities').replace(
      queryParameters: queryParams.isNotEmpty ? queryParams : null,
    );
    final response = await http.get(
      uri,
      headers: {
        'Accept': 'application/json',
      },
    ).timeout(AppConstants.requestTimeout);
    return _handleListResponse(response);
  }

  static Future<Map<String, dynamic>> getInstitutionDetails(String id) async {
    final response = await http.get(
      Uri.parse('$baseUrl/institutions/$id'),
      headers: {
        'Accept': 'application/json',
      },
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> requestInstitution({
    required String name,
    required String city,
    required String state,
    String? address,
    String? website,
    String? officialEmail,
    List<String>? emailDomains,
    String? universityName,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final body = <String, dynamic>{
      'name': name.trim(),
      'city': city.trim(),
      'state': state.trim(),
      if (address != null && address.trim().isNotEmpty) 'address': address.trim(),
      if (website != null && website.trim().isNotEmpty) 'website': website.trim(),
      if (officialEmail != null && officialEmail.trim().isNotEmpty)
        'official_email': officialEmail.trim(),
      if (emailDomains != null && emailDomains.isNotEmpty)
        'email_domains': emailDomains,
      if (universityName != null && universityName.trim().isNotEmpty)
        'university_name': universityName.trim(),
    };
    final response = await http.post(
      Uri.parse('$baseUrl/institutions/requests'),
      headers: {
        'Authorization': 'Bearer $token',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode(body),
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>?> getUserInstitution({
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http.get(
      Uri.parse('$baseUrl/users/me/institution'),
      headers: {
        'Authorization': 'Bearer $token',
        'Accept': 'application/json',
      },
    ).timeout(AppConstants.requestTimeout);
    if (response.statusCode == 200) {
      if (response.body.isEmpty || response.body == 'null') return null;
      return jsonDecode(response.body) as Map<String, dynamic>;
    }
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>?> setUserInstitution({
    String? institutionId,
    String? departmentId,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final body = <String, dynamic>{
      'institution_id': institutionId,
      'department_id': departmentId,
    };
    final response = await http.put(
      Uri.parse('$baseUrl/users/me/institution'),
      headers: {
        'Authorization': 'Bearer $token',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode(body),
    ).timeout(AppConstants.requestTimeout);
    if (response.statusCode == 200) {
      if (response.body.isEmpty || response.body == 'null') return null;
      return jsonDecode(response.body) as Map<String, dynamic>;
    }
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> sendCollegeEmailOtp({
    required String email,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http.post(
      Uri.parse('$baseUrl/users/me/institution/verify-email'),
      headers: {
        'Authorization': 'Bearer $token',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode({'email': email.trim()}),
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> confirmCollegeEmailOtp({
    required String email,
    required String otpCode,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http.post(
      Uri.parse('$baseUrl/users/me/institution/confirm-otp'),
      headers: {
        'Authorization': 'Bearer $token',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode({
        'email': email.trim(),
        'otp_code': otpCode.trim(),
      }),
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  // ==========================================
  // Admin University & Institution Network
  // ==========================================

  static Future<List<dynamic>> adminGetUniversities({
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http.get(
      Uri.parse('$baseUrl/admin/universities'),
      headers: {
        'Authorization': 'Bearer $token',
        'Accept': 'application/json',
      },
    ).timeout(AppConstants.requestTimeout);
    return _handleListResponse(response);
  }

  static Future<Map<String, dynamic>> adminCreateUniversity({
    required String name,
    String? shortName,
    required String state,
    required String city,
    String? website,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final body = {
      'name': name.trim(),
      if (shortName != null && shortName.trim().isNotEmpty)
        'short_name': shortName.trim(),
      'state': state.trim(),
      'city': city.trim(),
      if (website != null && website.trim().isNotEmpty)
        'website': website.trim(),
      'status': 'VERIFIED',
    };
    final response = await http.post(
      Uri.parse('$baseUrl/admin/universities'),
      headers: {
        'Authorization': 'Bearer $token',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode(body),
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> adminUpdateUniversity({
    required String id,
    String? name,
    String? shortName,
    String? state,
    String? city,
    String? website,
    String? status,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final body = <String, dynamic>{
      if (name != null) 'name': name.trim(),
      if (shortName != null) 'short_name': shortName.trim(),
      if (state != null) 'state': state.trim(),
      if (city != null) 'city': city.trim(),
      if (website != null) 'website': website.trim(),
      'status': ?status,
    };
    final response = await http.patch(
      Uri.parse('$baseUrl/admin/universities/$id'),
      headers: {
        'Authorization': 'Bearer $token',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode(body),
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<List<dynamic>> adminGetInstitutions({
    String? status,
    String? query,
    int page = 1,
    int pageSize = 50,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final queryParams = <String, String>{
      'page': page.toString(),
      'page_size': pageSize.toString(),
      if (status != null && status.isNotEmpty) 'status': status,
      if (query != null && query.isNotEmpty) 'q': query,
    };
    final uri = Uri.parse('$baseUrl/admin/institutions').replace(queryParameters: queryParams);
    final response = await http.get(
      uri,
      headers: {
        'Authorization': 'Bearer $token',
        'Accept': 'application/json',
      },
    ).timeout(AppConstants.requestTimeout);
    return _handleListResponse(response);
  }

  static Future<Map<String, dynamic>> adminApproveInstitution({
    required String id,
    String? reason,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http.post(
      Uri.parse('$baseUrl/admin/institutions/$id/approve'),
      headers: {
        'Authorization': 'Bearer $token',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode({'reason': ?reason}),
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> adminRejectInstitution({
    required String id,
    String? reason,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http.post(
      Uri.parse('$baseUrl/admin/institutions/$id/reject'),
      headers: {
        'Authorization': 'Bearer $token',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode({'reason': ?reason}),
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> adminSuspendInstitution({
    required String id,
    String? reason,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http.post(
      Uri.parse('$baseUrl/admin/institutions/$id/suspend'),
      headers: {
        'Authorization': 'Bearer $token',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode({'reason': ?reason}),
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> adminReactivateInstitution({
    required String id,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http.post(
      Uri.parse('$baseUrl/admin/institutions/$id/reactivate'),
      headers: {
        'Authorization': 'Bearer $token',
        'Accept': 'application/json',
      },
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> adminUpdateInstitution({
    required String id,
    required Map<String, dynamic> data,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http.patch(
      Uri.parse('$baseUrl/admin/institutions/$id'),
      headers: {
        'Authorization': 'Bearer $token',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode(data),
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> adminAddDepartment({
    required String institutionId,
    required String name,
    required String code,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http.post(
      Uri.parse('$baseUrl/admin/institutions/$institutionId/departments'),
      headers: {
        'Authorization': 'Bearer $token',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode({
        'name': name.trim(),
        'code': code.trim().toUpperCase(),
      }),
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> adminDeleteDepartment({
    required String institutionId,
    required String departmentId,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http.delete(
      Uri.parse('$baseUrl/admin/institutions/$institutionId/departments/$departmentId'),
      headers: {
        'Authorization': 'Bearer $token',
        'Accept': 'application/json',
      },
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<List<dynamic>> adminGetInstitutionMembers({
    required String institutionId,
    int page = 1,
    int pageSize = 50,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final uri = Uri.parse('$baseUrl/admin/institutions/$institutionId/members')
        .replace(queryParameters: {
      'page': page.toString(),
      'page_size': pageSize.toString(),
    });
    final response = await http.get(
      uri,
      headers: {
        'Authorization': 'Bearer $token',
        'Accept': 'application/json',
      },
    ).timeout(AppConstants.requestTimeout);
    return _handleListResponse(response);
  }

  static Future<Map<String, dynamic>> adminUpdateMemberVerification({
    required String institutionId,
    required String userId,
    required String verification,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http.patch(
      Uri.parse('$baseUrl/admin/institutions/$institutionId/members/$userId'),
      headers: {
        'Authorization': 'Bearer $token',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode({
        'verification': verification,
      }),
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  // ============================================================
  // PHASE 4: EXPLORE & PUBLIC REACH
  // ============================================================

  static Future<Map<String, dynamic>> getExplorePublicContent({
    String? query,
    String? tag,
    String? institutionId,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final params = <String, String>{};
    if (query != null && query.isNotEmpty) params['q'] = query;
    if (tag != null && tag.isNotEmpty) params['tag'] = tag;
    if (institutionId != null && institutionId.isNotEmpty) params['institution_id'] = institutionId;

    final uri = Uri.parse('$baseUrl/explore/public-content').replace(queryParameters: params.isNotEmpty ? params : null);
    final response = await http.get(
      uri,
      headers: {
        if (token.isNotEmpty) 'Authorization': 'Bearer $token',
        'Accept': 'application/json',
      },
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getTeacherPublicReach({String? accessToken}) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http.get(
      Uri.parse('$baseUrl/teachers/analytics/public-reach'),
      headers: {
        'Authorization': 'Bearer $token',
        'Accept': 'application/json',
      },
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  // ============================================================
  // PHASE 5: TRUST & SAFETY REPORTS AND MODERATION
  // ============================================================

  static Future<Map<String, dynamic>> submitReport({
    required String targetType,
    required String targetId,
    required String category,
    required String description,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http.post(
      Uri.parse('$baseUrl/reports'),
      headers: {
        'Authorization': 'Bearer $token',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode({
        'target_type': targetType,
        'target_id': targetId,
        'category': category,
        'description': description,
      }),
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getAdminDashboardStats({String? accessToken}) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http.get(
      Uri.parse('$baseUrl/admin/dashboard/stats'),
      headers: {
        'Authorization': 'Bearer $token',
        'Accept': 'application/json',
      },
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> getAdminUserDetail({
    required String userId,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http.get(
      Uri.parse('$baseUrl/admin/users/$userId'),
      headers: {
        'Authorization': 'Bearer $token',
        'Accept': 'application/json',
      },
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> suspendUser({
    required String userId,
    required String reason,
    int? days,
    String? suspendedUntil,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    String? until = suspendedUntil;
    if (until == null && days != null) {
      until = DateTime.now().toUtc().add(Duration(days: days)).toIso8601String();
    }
    final body = <String, dynamic>{'reason': reason};
    if (until != null) body['suspended_until'] = until;

    final response = await http.post(
      Uri.parse('$baseUrl/admin/users/$userId/suspend'),
      headers: {
        'Authorization': 'Bearer $token',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode(body),
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> reactivateUser({
    required String userId,
    String? reason,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http.post(
      Uri.parse('$baseUrl/admin/users/$userId/reactivate'),
      headers: {
        'Authorization': 'Bearer $token',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode({'reason': reason}),
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> banUser({
    required String userId,
    required String reason,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http.post(
      Uri.parse('$baseUrl/admin/users/$userId/ban'),
      headers: {
        'Authorization': 'Bearer $token',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode({
        'reason': reason,
      }),
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<List<dynamic>> getAdminReports({
    String? status,
    String? category,
    String? targetType,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final params = <String, String>{};
    if (status != null && status.isNotEmpty && status != 'ALL') params['status'] = status;
    if (category != null && category.isNotEmpty && category != 'ALL') params['category'] = category;
    if (targetType != null && targetType.isNotEmpty && targetType != 'ALL') params['target_type'] = targetType;

    final uri = Uri.parse('$baseUrl/admin/reports').replace(queryParameters: params.isNotEmpty ? params : null);
    final response = await http.get(
      uri,
      headers: {
        'Authorization': 'Bearer $token',
        'Accept': 'application/json',
      },
    ).timeout(AppConstants.requestTimeout);
    return _handleListResponse(response);
  }

  static Future<Map<String, dynamic>> reviewReport({
    required String reportId,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final response = await http.post(
      Uri.parse('$baseUrl/admin/reports/$reportId/review'),
      headers: {
        'Authorization': 'Bearer $token',
        'Accept': 'application/json',
      },
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> resolveReport({
    required String reportId,
    required String action,
    String? adminNotes,
    int? suspensionDays,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final body = <String, dynamic>{'action': action};
    if (adminNotes != null) body['admin_notes'] = adminNotes;
    if (suspensionDays != null) body['suspension_days'] = suspensionDays;

    final response = await http.post(
      Uri.parse('$baseUrl/admin/reports/$reportId/resolve'),
      headers: {
        'Authorization': 'Bearer $token',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode(body),
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }

  static Future<Map<String, dynamic>> rejectReport({
    required String reportId,
    String? adminNotes,
    String? accessToken,
  }) async {
    final token = accessToken ?? await TokenStorage.getAccessToken() ?? '';
    final body = <String, dynamic>{};
    if (adminNotes != null) body['admin_notes'] = adminNotes;

    final response = await http.post(
      Uri.parse('$baseUrl/admin/reports/$reportId/reject'),
      headers: {
        'Authorization': 'Bearer $token',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode(body),
    ).timeout(AppConstants.requestTimeout);
    return _handleResponse(response);
  }
}


