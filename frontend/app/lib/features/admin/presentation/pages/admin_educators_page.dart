import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../../core/network/api_client.dart';
import '../../../../core/storage/token_storage.dart';
import '../../../auth/presentation/providers/auth_provider.dart';
import '../widgets/admin_institutions_view.dart';
import 'faculty_detail_page.dart';

class AdminEducatorsPage extends ConsumerStatefulWidget {
  final int initialTabIndex;

  const AdminEducatorsPage({
    super.key,
    this.initialTabIndex = 0,
  });

  @override
  ConsumerState<AdminEducatorsPage> createState() => _AdminEducatorsPageState();
}

class _AdminEducatorsPageState extends ConsumerState<AdminEducatorsPage> {
  late int _currentIndex;
  final GlobalKey<AdminInstitutionsViewState> _institutionsKey = GlobalKey<AdminInstitutionsViewState>();

  // Overview State
  bool _isLoadingOverview = true;
  String? _errorOverview;
  Map<String, dynamic> _overviewData = {};
  List<dynamic> _recentActivity = [];

  // Applications State
  bool _isLoadingApps = true;
  String? _errorApps;
  List<dynamic> _applications = [];
  String _appStatusFilter = 'PENDING';
  String _appSearchQuery = '';
  int _appPage = 1;
  int _appTotalPages = 1;
  int _pendingAppsCount = 0;
  final TextEditingController _appSearchController = TextEditingController();
  final ScrollController _appScrollController = ScrollController();
  Timer? _appDebounce;

  // Faculty State
  bool _isLoadingFaculty = true;
  String? _errorFaculty;
  List<dynamic> _educators = [];
  String _facultyStatusFilter = 'ALL';
  String _facultySearchQuery = '';
  String _facultySort = 'newest';
  int _facultyPage = 1;
  int _facultyTotalPages = 1;
  final TextEditingController _facultySearchController = TextEditingController();
  final ScrollController _facultyScrollController = ScrollController();
  Timer? _facultyDebounce;

  // Dashboard Stats State
  Map<String, dynamic> _dashboardStats = {};

  // Users Directory & Moderation State
  int _userViewMode = 0; // 0: Users, 1: Faculty
  bool _isLoadingUsers = true;
  String? _errorUsers;
  List<dynamic> _users = [];
  String _userRoleFilter = 'ALL';
  String _userStatusFilter = 'ALL';
  String _userSearchQuery = '';
  int _userPage = 1;
  int _userTotalPages = 1;
  final TextEditingController _userSearchController = TextEditingController();
  final ScrollController _userScrollController = ScrollController();
  Timer? _userDebounce;

  // Moderation Reports State
  bool _isLoadingReports = true;
  String? _errorReports;
  List<dynamic> _reports = [];
  String _reportStatusFilter = 'ALL';
  String _reportTargetFilter = 'ALL';

  // Profile & Audit State
  bool _isLoadingProfile = true;
  String? _errorProfile;
  Map<String, dynamic> _adminProfile = {};
  List<dynamic> _auditLogs = [];
  int _auditPage = 1;
  int _auditTotalPages = 1;
  bool _isLoadingAuditMore = false;
  final ScrollController _auditScrollController = ScrollController();

  final Set<String> _processingIds = {};

  @override
  void initState() {
    super.initState();
    _currentIndex = widget.initialTabIndex;

    _appScrollController.addListener(_onAppScroll);
    _facultyScrollController.addListener(_onFacultyScroll);
    _auditScrollController.addListener(_onAuditScroll);
    _userScrollController.addListener(_onUserScroll);

    _loadOverview();
    _loadApplications(reset: true);
    _loadEducators(reset: true);
    _loadUsers(reset: true);
    _loadReports();
    _loadAdminProfileAndAudit();
  }

  @override
  void dispose() {
    _appDebounce?.cancel();
    _facultyDebounce?.cancel();
    _userDebounce?.cancel();
    _appSearchController.dispose();
    _facultySearchController.dispose();
    _userSearchController.dispose();
    _appScrollController.dispose();
    _facultyScrollController.dispose();
    _userScrollController.dispose();
    _auditScrollController.dispose();
    super.dispose();
  }

  void _onAppScroll() {
    if (_appScrollController.hasClients &&
        _appScrollController.position.pixels >=
            _appScrollController.position.maxScrollExtent - 200 &&
        !_isLoadingApps &&
        _appPage < _appTotalPages) {
      _loadApplications(page: _appPage + 1);
    }
  }

  void _onFacultyScroll() {
    if (_facultyScrollController.hasClients &&
        _facultyScrollController.position.pixels >=
            _facultyScrollController.position.maxScrollExtent - 200 &&
        !_isLoadingFaculty &&
        _facultyPage < _facultyTotalPages) {
      _loadEducators(page: _facultyPage + 1);
    }
  }

  void _onUserScroll() {
    if (_userScrollController.hasClients &&
        _userScrollController.position.pixels >=
            _userScrollController.position.maxScrollExtent - 200 &&
        !_isLoadingUsers &&
        _userPage < _userTotalPages) {
      _loadUsers(page: _userPage + 1);
    }
  }

  void _onAuditScroll() {
    if (_auditScrollController.hasClients &&
        _auditScrollController.position.pixels >=
            _auditScrollController.position.maxScrollExtent - 200 &&
        !_isLoadingAuditMore &&
        _auditPage < _auditTotalPages) {
      _loadMoreAudit();
    }
  }

  // ============================================================
  // DATA LOADERS
  // ============================================================

  Future<void> _loadOverview() async {
    setState(() {
      _isLoadingOverview = true;
      _errorOverview = null;
    });

    try {
      final token = await TokenStorage.getAccessToken();
      final results = await Future.wait([
        ApiClient.getAdminOverview(accessToken: token),
        ApiClient.getAdminAuditLog(page: 1, pageSize: 5, accessToken: token),
        ApiClient.getAdminDashboardStats(accessToken: token),
      ]);

      if (mounted) {
        setState(() {
          _overviewData = results[0];
          _recentActivity = (results[1]['items'] as List<dynamic>?) ?? [];
          _dashboardStats = results[2];
          _pendingAppsCount = (_dashboardStats['pending_applications'] as int?) ??
              (_overviewData['pending_applications'] as int?) ?? _pendingAppsCount;
          _isLoadingOverview = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _errorOverview = e.toString().replaceAll('Exception: ', '').trim();
          _isLoadingOverview = false;
        });
      }
    }
  }

  Future<void> _loadApplications({bool reset = false, int page = 1}) async {
    if (reset) {
      setState(() {
        _isLoadingApps = true;
        _errorApps = null;
        _appPage = 1;
      });
    }

    try {
      final token = await TokenStorage.getAccessToken();
      final data = await ApiClient.getAdminEducatorApplicationsPaginated(
        accessToken: token,
        status: _appStatusFilter == 'ALL' ? null : _appStatusFilter,
        q: _appSearchQuery.length >= 2 ? _appSearchQuery : null,
        page: page,
        pageSize: 20,
      );

      final newItems = (data['items'] as List<dynamic>?) ?? [];
      final totalPages = (data['total_pages'] as int?) ?? 1;

      if (mounted) {
        setState(() {
          if (reset || page == 1) {
            _applications = newItems;
          } else {
            _applications.addAll(newItems);
          }
          _appPage = page;
          _appTotalPages = totalPages;
          _isLoadingApps = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _errorApps = e.toString().replaceAll('Exception: ', '').trim();
          _isLoadingApps = false;
        });
      }
    }
  }

  Future<void> _loadEducators({bool reset = false, int page = 1}) async {
    if (reset) {
      setState(() {
        _isLoadingFaculty = true;
        _errorFaculty = null;
        _facultyPage = 1;
      });
    }

    try {
      final token = await TokenStorage.getAccessToken();
      final data = await ApiClient.getAdminEducators(
        accessToken: token,
        status: _facultyStatusFilter == 'ALL' ? null : _facultyStatusFilter.toLowerCase(),
        q: _facultySearchQuery.length >= 2 ? _facultySearchQuery : null,
        sort: _facultySort,
        page: page,
        pageSize: 20,
      );

      final newItems = (data['items'] as List<dynamic>?) ?? [];
      final totalPages = (data['total_pages'] as int?) ?? 1;

      if (mounted) {
        setState(() {
          if (reset || page == 1) {
            _educators = newItems;
          } else {
            _educators.addAll(newItems);
          }
          _facultyPage = page;
          _facultyTotalPages = totalPages;
          _isLoadingFaculty = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _errorFaculty = e.toString().replaceAll('Exception: ', '').trim();
          _isLoadingFaculty = false;
        });
      }
    }
  }

  Future<void> _loadAdminProfileAndAudit() async {
    setState(() {
      _isLoadingProfile = true;
      _errorProfile = null;
    });

    try {
      final token = await TokenStorage.getAccessToken();
      final results = await Future.wait([
        ApiClient.getAdminProfile(accessToken: token),
        ApiClient.getAdminAuditLog(page: 1, pageSize: 20, accessToken: token),
      ]);

      if (mounted) {
        setState(() {
          _adminProfile = results[0];
          _auditLogs = (results[1]['items'] as List<dynamic>?) ?? [];
          _auditPage = 1;
          _auditTotalPages = (results[1]['total_pages'] as int?) ?? 1;
          _isLoadingProfile = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _errorProfile = e.toString().replaceAll('Exception: ', '').trim();
          _isLoadingProfile = false;
        });
      }
    }
  }

  Future<void> _loadMoreAudit() async {
    if (_isLoadingAuditMore || _auditPage >= _auditTotalPages) return;
    setState(() => _isLoadingAuditMore = true);

    try {
      final token = await TokenStorage.getAccessToken();
      final nextPage = _auditPage + 1;
      final data = await ApiClient.getAdminAuditLog(
        page: nextPage,
        pageSize: 20,
        accessToken: token,
      );
      final newItems = (data['items'] as List<dynamic>?) ?? [];
      if (mounted) {
        setState(() {
          _auditLogs.addAll(newItems);
          _auditPage = nextPage;
          _auditTotalPages = (data['total_pages'] as int?) ?? _auditTotalPages;
          _isLoadingAuditMore = false;
        });
      }
    } catch (_) {
      if (mounted) setState(() => _isLoadingAuditMore = false);
    }
  }

  // ============================================================
  // APPLICATION ACTIONS
  // ============================================================

  Future<void> _handleApproveApplication(String applicationId) async {
    setState(() => _processingIds.add(applicationId));

    try {
      final token = await TokenStorage.getAccessToken();
      if (token == null || token.isEmpty) return;
      await ApiClient.approveEducatorApplication(
        applicationId: applicationId,
        accessToken: token,
      );

      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Educator application approved! Role updated to educator.'),
          backgroundColor: Color(0xFF10B981),
        ),
      );
      _loadApplications(reset: true);
      _loadEducators(reset: true);
      _loadOverview();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Approval failed: ${e.toString().replaceAll('Exception: ', '')}'),
          backgroundColor: Colors.red.shade700,
        ),
      );
    } finally {
      if (mounted) setState(() => _processingIds.remove(applicationId));
    }
  }

  Future<void> _handleRejectApplication(String applicationId) async {
    final noteController = TextEditingController();
    final shouldReject = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Reject Educator Application'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Specify an optional note/reason for rejecting this applicant:',
              style: TextStyle(fontSize: 13),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: noteController,
              maxLines: 3,
              decoration: InputDecoration(
                hintText: 'e.g. Incomplete credentials or eligibility criteria not met.',
                hintStyle: TextStyle(fontSize: 12, color: Colors.grey.shade400),
                border: const OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 6,
              children: [
                ActionChip(
                  avatar: const Icon(Icons.quickreply_rounded, size: 14),
                  label: const Text('Document unclear, please re-upload', style: TextStyle(fontSize: 11)),
                  onPressed: () {
                    noteController.text = 'Document unclear, please re-upload';
                  },
                ),
              ],
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: Colors.red),
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('Reject'),
          ),
        ],
      ),
    );

    if (shouldReject != true) return;

    setState(() => _processingIds.add(applicationId));

    try {
      final token = await TokenStorage.getAccessToken();
      if (token == null || token.isEmpty) return;
      final note = noteController.text.trim();
      await ApiClient.rejectEducatorApplication(
        applicationId: applicationId,
        accessToken: token,
        adminNote: note.isNotEmpty ? note : null,
      );

      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Educator application rejected.'),
          backgroundColor: Colors.orange,
        ),
      );
      _loadApplications(reset: true);
      _loadOverview();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Rejection failed: ${e.toString().replaceAll('Exception: ', '')}'),
          backgroundColor: Colors.red.shade700,
        ),
      );
    } finally {
      if (mounted) setState(() => _processingIds.remove(applicationId));
    }
  }

  Future<void> _handleRequestInfoApplication(String applicationId) async {
    final messageController = TextEditingController();
    final shouldSend = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Request More Information'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Specify what additional information or documents the applicant must provide:',
              style: TextStyle(fontSize: 13),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: messageController,
              maxLines: 3,
              decoration: InputDecoration(
                hintText: 'e.g. Please upload an official departmental letter or faculty ID.',
                border: OutlineInputBorder(borderRadius: BorderRadius.circular(8)),
              ),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: Colors.amber.shade800),
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('Send Request'),
          ),
        ],
      ),
    );

    if (shouldSend != true) return;
    final message = messageController.text.trim();
    if (message.isEmpty) return;

    setState(() => _processingIds.add(applicationId));
    try {
      final token = await TokenStorage.getAccessToken();
      if (token == null || token.isEmpty) return;
      await ApiClient.requestMoreEducatorInfo(
        applicationId: applicationId,
        accessToken: token,
        message: message,
      );

      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Information request sent to applicant.'),
          backgroundColor: Colors.amber,
        ),
      );
      _loadApplications(reset: true);
      _loadOverview();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Failed to request info: ${e.toString().replaceAll('Exception: ', '')}'),
          backgroundColor: Colors.red.shade700,
        ),
      );
    } finally {
      if (mounted) setState(() => _processingIds.remove(applicationId));
    }
  }

  Future<void> _viewDocument(String applicationId, Map<String, dynamic> doc) async {
    final docId = doc['id']?.toString();
    if (docId == null) return;

    if (doc['is_deleted'] == true || doc['deleted_at'] != null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Document deleted after review (30-day retention)'),
          backgroundColor: Colors.orange,
        ),
      );
      return;
    }

    try {
      final token = await TokenStorage.getAccessToken();
      if (token == null || token.isEmpty) return;

      final res = await ApiClient.getAdminDocumentSignedUrl(
        accessToken: token,
        applicationId: applicationId,
        documentId: docId,
      );

      final signedUrl = res['signed_url']?.toString();
      final mimeType = res['mime_type']?.toString() ?? doc['mime_type']?.toString() ?? '';

      if (signedUrl == null || signedUrl.isEmpty) {
        throw Exception('Signed URL not available.');
      }

      if (mimeType == 'application/pdf' || signedUrl.toLowerCase().contains('.pdf')) {
        final uri = Uri.parse(signedUrl);
        if (await canLaunchUrl(uri)) {
          await launchUrl(uri, mode: LaunchMode.externalApplication);
        } else {
          throw Exception('Could not launch PDF viewer.');
        }
      } else {
        if (!mounted) return;
        showDialog(
          context: context,
          builder: (ctx) => Dialog(
            backgroundColor: Colors.transparent,
            insetPadding: const EdgeInsets.all(12),
            child: Stack(
              alignment: Alignment.topRight,
              children: [
                Container(
                  width: double.infinity,
                  height: MediaQuery.of(context).size.height * 0.75,
                  decoration: BoxDecoration(
                    color: Colors.black,
                    borderRadius: BorderRadius.circular(16),
                  ),
                  child: ClipRRect(
                    borderRadius: BorderRadius.circular(16),
                    child: InteractiveViewer(
                      panEnabled: true,
                      minScale: 0.5,
                      maxScale: 4.0,
                      child: Center(
                        child: Image.network(
                          signedUrl,
                          fit: BoxFit.contain,
                          loadingBuilder: (ctx, child, progress) {
                            if (progress == null) return child;
                            return const Center(
                              child: CircularProgressIndicator(color: Colors.white),
                            );
                          },
                          errorBuilder: (ctx, err, stack) => const Center(
                            child: Text(
                              'Failed to load image',
                              style: TextStyle(color: Colors.white),
                            ),
                          ),
                        ),
                      ),
                    ),
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.all(8.0),
                  child: CircleAvatar(
                    backgroundColor: Colors.black54,
                    child: IconButton(
                      icon: const Icon(Icons.close, color: Colors.white, size: 20),
                      onPressed: () => Navigator.of(ctx).pop(),
                    ),
                  ),
                ),
              ],
            ),
          ),
        );
      }
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Failed to view document: ${e.toString().replaceAll('Exception: ', '')}'),
          backgroundColor: Colors.red.shade700,
        ),
      );
    }
  }

  // ============================================================
  // EDIT DISPLAY NAME & LOGOUT
  // ============================================================

  Future<void> _showEditNameDialog() async {
    final currentName = _adminProfile['name']?.toString() ?? '';
    final nameController = TextEditingController(text: currentName);

    final newName = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Edit Display Name'),
        content: TextField(
          controller: nameController,
          decoration: const InputDecoration(
            labelText: 'Display Name',
            border: OutlineInputBorder(),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(ctx).pop(nameController.text.trim()),
            child: const Text('Save'),
          ),
        ],
      ),
    );

    if (newName == null || newName.isEmpty || newName == currentName) return;

    try {
      final token = await TokenStorage.getAccessToken();
      await ApiClient.updateAdminProfileName(displayName: newName, accessToken: token);
      if (mounted) {
        setState(() {
          _adminProfile['name'] = newName;
        });
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Display name updated successfully!'),
            backgroundColor: Color(0xFF10B981),
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Failed to update name: ${e.toString().replaceAll('Exception: ', '')}'),
            backgroundColor: Colors.red.shade700,
          ),
        );
      }
    }
  }

  Future<void> _handleLogout() async {
    final shouldLogout = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Admin Logout'),
        content: const Text('Are you sure you want to log out of the admin panel?'),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: Colors.red),
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('Logout'),
          ),
        ],
      ),
    );
    if (shouldLogout == true && mounted) {
      await ref.read(authNotifierProvider.notifier).logout(context: context);
    }
  }

  // ============================================================
  // HELPERS
  // ============================================================

  String _formatDocType(String? type) {
    switch (type) {
      case 'AADHAAR_MASKED':
        return 'Masked Aadhaar';
      case 'AADHAAR':
        return 'Aadhaar Card';
      case 'PAN':
        return 'PAN Card';
      case 'PASSPORT':
        return 'Passport';
      case 'DRIVING_LICENCE':
        return 'Driving Licence';
      case 'VOTER_ID':
        return 'Voter ID';
      case 'OTHER_GOVT_ID':
        return 'Government ID';
      case 'COLLEGE_ID':
        return 'College / Faculty ID';
      default:
        return type ?? 'Document';
    }
  }

  String _formatDocSize(dynamic size) {
    final bytes = (size is int) ? size : int.tryParse(size?.toString() ?? '') ?? 0;
    if (bytes <= 0) return '';
    if (bytes < 1024) return '$bytes B';
    if (bytes < 1024 * 1024) return '${(bytes / 1024).toStringAsFixed(1)} KB';
    return '${(bytes / (1024 * 1024)).toStringAsFixed(2)} MB';
  }

  String _formatRelativeTime(String? dateStr) {
    if (dateStr == null || dateStr.isEmpty) return '';
    try {
      final dt = DateTime.parse(dateStr).toLocal();
      final diff = DateTime.now().difference(dt);
      if (diff.inSeconds < 60) return 'Just now';
      if (diff.inMinutes < 60) return '${diff.inMinutes}m ago';
      if (diff.inHours < 24) return '${diff.inHours}h ago';
      if (diff.inDays < 7) return '${diff.inDays}d ago';
      return '${dt.year}-${dt.month.toString().padLeft(2, '0')}-${dt.day.toString().padLeft(2, '0')}';
    } catch (_) {
      return dateStr.length >= 10 ? dateStr.substring(0, 10) : dateStr;
    }
  }


  // ============================================================
  // USERS DIRECTORY & MODERATION LOADERS
  // ============================================================

  Future<void> _loadUsers({bool reset = false, int page = 1}) async {
    if (reset) {
      setState(() {
        _isLoadingUsers = true;
        _errorUsers = null;
        _userPage = 1;
        _users = [];
      });
    }

    try {
      final token = await TokenStorage.getAccessToken();
      final res = await ApiClient.getAdminUsers(
        role: _userRoleFilter == 'ALL' ? null : _userRoleFilter,
        status: _userStatusFilter == 'ALL' ? null : _userStatusFilter,
        q: _userSearchQuery.trim().length >= 2 ? _userSearchQuery.trim() : null,
        page: page,
        pageSize: 20,
        accessToken: token,
      );

      if (mounted) {
        final items = (res['items'] as List<dynamic>?) ?? [];
        setState(() {
          if (reset || page == 1) {
            _users = items;
          } else {
            _users.addAll(items);
          }
          _userPage = res['page'] ?? page;
          _userTotalPages = res['total_pages'] ?? 1;
          _isLoadingUsers = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _errorUsers = e.toString().replaceAll('Exception: ', '').trim();
          _isLoadingUsers = false;
        });
      }
    }
  }

  void _onUserSearchChanged(String val) {
    _userDebounce?.cancel();
    _userDebounce = Timer(const Duration(milliseconds: 350), () {
      if (mounted) {
        setState(() => _userSearchQuery = val);
        _loadUsers(reset: true);
      }
    });
  }

  // ============================================================
  // MODERATION REPORTS LOADERS
  // ============================================================

  Future<void> _loadReports() async {
    setState(() {
      _isLoadingReports = true;
      _errorReports = null;
    });

    try {
      final token = await TokenStorage.getAccessToken();
      final res = await ApiClient.getAdminReports(
        status: _reportStatusFilter == 'ALL' ? null : _reportStatusFilter,
        targetType: _reportTargetFilter == 'ALL' ? null : _reportTargetFilter,
        accessToken: token,
      );

      if (mounted) {
        setState(() {
          _reports = res;
          _isLoadingReports = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _errorReports = e.toString().replaceAll('Exception: ', '').trim();
          _isLoadingReports = false;
        });
      }
    }
  }

  Future<void> _reviewReport(String reportId) async {
    try {
      final token = await TokenStorage.getAccessToken();
      await ApiClient.reviewReport(reportId: reportId, accessToken: token);
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Report marked as Under Review.'), backgroundColor: Colors.blue),
        );
        _loadReports();
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(e.toString().replaceAll('Exception: ', '')), backgroundColor: Colors.red),
        );
      }
    }
  }

  void _showResolveReportDialog(Map<String, dynamic> report) {
    final reportId = report['id']?.toString() ?? '';
    final notesController = TextEditingController();
    String selectedAction = 'HIDE';
    int suspensionDays = 7;
    bool isSubmitting = false;

    showDialog(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (dialogCtx, setDialogState) {
          return AlertDialog(
            title: const Text('Resolve Moderation Report'),
            content: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Target: ${report['target_type']} • ${report['target_title'] ?? ''}',
                      style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 13)),
                  const SizedBox(height: 12),
                  const Text('Moderation Action *', style: TextStyle(fontWeight: FontWeight.w600, fontSize: 12)),
                  const SizedBox(height: 6),
                  DropdownButtonFormField<String>(
                    initialValue: selectedAction,
                    isExpanded: true,
                    decoration: const InputDecoration(border: OutlineInputBorder(), isDense: true),
                    items: const [
                      DropdownMenuItem(value: 'HIDE', child: Text('Hide Content (Author retains view)')),
                      DropdownMenuItem(value: 'RESTORE', child: Text('Restore Content (Unhide)')),
                      DropdownMenuItem(value: 'REMOVE', child: Text('Remove Content (Unpublish)')),
                      DropdownMenuItem(value: 'WARN', child: Text('Warn Author (Send system notification)')),
                      DropdownMenuItem(value: 'SUSPEND', child: Text('Suspend Author Account')),
                    ],
                    onChanged: (val) {
                      if (val != null) setDialogState(() => selectedAction = val);
                    },
                  ),
                  if (selectedAction == 'SUSPEND') ...[
                    const SizedBox(height: 12),
                    const Text('Suspension Days:', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
                    const SizedBox(height: 4),
                    DropdownButtonFormField<int>(
                      initialValue: suspensionDays,
                      decoration: const InputDecoration(border: OutlineInputBorder(), isDense: true),
                      items: const [
                        DropdownMenuItem(value: 3, child: Text('3 Days')),
                        DropdownMenuItem(value: 7, child: Text('7 Days (Default)')),
                        DropdownMenuItem(value: 14, child: Text('14 Days')),
                        DropdownMenuItem(value: 30, child: Text('30 Days')),
                      ],
                      onChanged: (val) {
                        if (val != null) setDialogState(() => suspensionDays = val);
                      },
                    ),
                  ],
                  const SizedBox(height: 12),
                  const Text('Admin Notes (Visible to reporter/author):', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
                  const SizedBox(height: 6),
                  TextField(
                    controller: notesController,
                    maxLines: 2,
                    decoration: const InputDecoration(
                      hintText: 'Explanation of resolution...',
                      border: OutlineInputBorder(),
                      isDense: true,
                    ),
                  ),
                ],
              ),
            ),
            actions: [
              TextButton(onPressed: () => Navigator.of(ctx).pop(), child: const Text('Cancel')),
              FilledButton(
                onPressed: isSubmitting
                    ? null
                    : () async {
                        setDialogState(() => isSubmitting = true);
                        final nav = Navigator.of(ctx);
                        final messenger = ScaffoldMessenger.of(context);
                        try {
                          final token = await TokenStorage.getAccessToken();
                          await ApiClient.resolveReport(
                            reportId: reportId,
                            action: selectedAction,
                            adminNotes: notesController.text.trim().isNotEmpty ? notesController.text.trim() : null,
                            suspensionDays: selectedAction == 'SUSPEND' ? suspensionDays : null,
                            accessToken: token,
                          );
                          nav.pop();
                          messenger.showSnackBar(
                            const SnackBar(content: Text('Report resolved successfully.'), backgroundColor: Color(0xFF10B981)),
                          );
                          _loadReports();
                        } catch (e) {
                          setDialogState(() => isSubmitting = false);
                          messenger.showSnackBar(
                            SnackBar(content: Text(e.toString().replaceAll('Exception: ', '')), backgroundColor: Colors.red),
                          );
                        }
                      },
                child: isSubmitting
                    ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2))
                    : const Text('Confirm Resolution'),
              ),
            ],
          );
        },
      ),
    );
  }

  void _showRejectReportDialog(Map<String, dynamic> report) {
    final reportId = report['id']?.toString() ?? '';
    final notesController = TextEditingController();
    bool isSubmitting = false;

    showDialog(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (dialogCtx, setDialogState) {
          return AlertDialog(
            title: const Text('Reject Report (No Violation)'),
            content: TextField(
              controller: notesController,
              maxLines: 2,
              decoration: const InputDecoration(
                labelText: 'Reason for rejection (Optional)',
                hintText: 'e.g. Content follows community guidelines.',
                border: OutlineInputBorder(),
              ),
            ),
            actions: [
              TextButton(onPressed: () => Navigator.of(ctx).pop(), child: const Text('Cancel')),
              FilledButton(
                onPressed: isSubmitting
                    ? null
                    : () async {
                        setDialogState(() => isSubmitting = true);
                        final nav = Navigator.of(ctx);
                        final messenger = ScaffoldMessenger.of(context);
                        try {
                          final token = await TokenStorage.getAccessToken();
                          await ApiClient.rejectReport(
                            reportId: reportId,
                            adminNotes: notesController.text.trim().isNotEmpty ? notesController.text.trim() : null,
                            accessToken: token,
                          );
                          nav.pop();
                          messenger.showSnackBar(
                            const SnackBar(content: Text('Report rejected.'), backgroundColor: Colors.grey),
                          );
                          _loadReports();
                        } catch (e) {
                          setDialogState(() => isSubmitting = false);
                          messenger.showSnackBar(
                            SnackBar(content: Text(e.toString().replaceAll('Exception: ', '')), backgroundColor: Colors.red),
                          );
                        }
                      },
                child: isSubmitting
                    ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2))
                    : const Text('Reject Report'),
              ),
            ],
          );
        },
      ),
    );
  }

  void _showUserDetailSheet(String userId) async {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(20))),
      builder: (sheetCtx) => _UserDetailSheet(
        userId: userId,
        onActionCompleted: () => _loadUsers(reset: true),
      ),
    );
  }



  // ============================================================
  // BUILD
  // ============================================================

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFFF8FAFC),
      appBar: AppBar(
        titleSpacing: 16,
        title: FittedBox(
          fit: BoxFit.scaleDown,
          alignment: Alignment.centerLeft,
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.admin_panel_settings_rounded, color: Colors.indigo),
              const SizedBox(width: 8),
              Text(
                _currentIndex == 0
                    ? 'Admin Dashboard'
                    : _currentIndex == 1
                        ? 'Educator Applications'
                        : _currentIndex == 2
                            ? 'Institutions & Campus'
                            : _currentIndex == 3
                                ? 'User Directory & Moderation'
                                : _currentIndex == 4
                                    ? 'Trust & Safety Reports'
                                    : 'Admin Profile & Audit',
                style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 18),
              ),
            ],
          ),
        ),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh_rounded),
            tooltip: 'Refresh',
            onPressed: () {
              if (_currentIndex == 0) _loadOverview();
              if (_currentIndex == 1) _loadApplications(reset: true);
              if (_currentIndex == 2) _institutionsKey.currentState?.reload();
              if (_currentIndex == 3) _loadUsers(reset: true);
              if (_currentIndex == 4) _loadReports();
              if (_currentIndex == 5) _loadAdminProfileAndAudit();
            },
          ),
          IconButton(
            icon: const Icon(Icons.logout, color: Colors.red),
            tooltip: 'Logout',
            onPressed: _handleLogout,
          ),
          const SizedBox(width: 8),
        ],
        backgroundColor: Colors.white,
        elevation: 0,
      ),
      body: IndexedStack(
        index: _currentIndex,
        children: [
          _buildOverviewTab(),
          _buildApplicationsTab(),
          AdminInstitutionsView(key: _institutionsKey),
          _buildUsersTab(),
          _buildReportsTab(),
          _buildProfileTab(),
        ],
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _currentIndex,
        onDestinationSelected: (index) {
          setState(() => _currentIndex = index);
        },
        backgroundColor: Colors.white,
        elevation: 4,
        destinations: [
          const NavigationDestination(
            icon: Icon(Icons.dashboard_outlined),
            selectedIcon: Icon(Icons.dashboard_rounded, color: Colors.indigo),
            label: 'Dashboard',
          ),
          NavigationDestination(
            icon: Badge(
              isLabelVisible: _pendingAppsCount > 0,
              label: Text('$_pendingAppsCount'),
              child: const Icon(Icons.assignment_outlined),
            ),
            selectedIcon: Badge(
              isLabelVisible: _pendingAppsCount > 0,
              label: Text('$_pendingAppsCount'),
              child: const Icon(Icons.assignment_rounded, color: Colors.indigo),
            ),
            label: 'Applications',
          ),
          const NavigationDestination(
            icon: Icon(Icons.account_balance_outlined),
            selectedIcon: Icon(Icons.account_balance_rounded, color: Colors.indigo),
            label: 'Institutions',
          ),
          const NavigationDestination(
            icon: Icon(Icons.people_outline_rounded),
            selectedIcon: Icon(Icons.people_rounded, color: Colors.indigo),
            label: 'Users',
          ),
          NavigationDestination(
            icon: Badge(
              isLabelVisible: (_dashboardStats['open_reports'] ?? 0) > 0,
              label: Text('${_dashboardStats['open_reports'] ?? 0}'),
              child: const Icon(Icons.flag_outlined),
            ),
            selectedIcon: Badge(
              isLabelVisible: (_dashboardStats['open_reports'] ?? 0) > 0,
              label: Text('${_dashboardStats['open_reports'] ?? 0}'),
              child: const Icon(Icons.flag_rounded, color: Colors.red),
            ),
            label: 'Reports',
          ),
          const NavigationDestination(
            icon: Icon(Icons.person_outline_rounded),
            selectedIcon: Icon(Icons.person_rounded, color: Colors.indigo),
            label: 'Profile',
          ),
        ],
      ),
    );
  }

  // ============================================================
  // TAB 0: OVERVIEW
  // ============================================================

  Widget _buildOverviewTab() {
    if (_isLoadingOverview) {
      return const Center(child: CircularProgressIndicator());
    }

    if (_errorOverview != null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(Icons.error_outline_rounded, size: 48, color: Colors.red.shade400),
              const SizedBox(height: 12),
              Text(_errorOverview!, textAlign: TextAlign.center, style: TextStyle(color: Colors.red.shade700)),
              const SizedBox(height: 16),
              ElevatedButton(onPressed: _loadOverview, child: const Text('Retry')),
            ],
          ),
        ),
      );
    }

    final pending = _dashboardStats['pending_applications'] ?? _overviewData['pending_applications'] ?? 0;
    final verified = _dashboardStats['verified_educators'] ?? _overviewData['verified_educators'] ?? 0;
    final students = _dashboardStats['total_students'] ?? _overviewData['students'] ?? 0;
    final active = _dashboardStats['active_students_this_week'] ?? _overviewData['active_users_this_week'] ?? 0;
    final submissions = _dashboardStats['submissions_this_week'] ?? _overviewData['submissions_today'] ?? 0;
    final problemsSolved = _dashboardStats['problems_solved'] ?? 0;
    final openReports = _dashboardStats['open_reports'] ?? 0;
    final verifiedInstitutions = _dashboardStats['institutions_verified'] ?? 0;
    final publicProblems = _dashboardStats['published_public_problems'] ?? 0;
    final publicQuizzes = _dashboardStats['published_public_quizzes'] ?? 0;
    final teamsCount = (_dashboardStats['public_teams'] ?? 0) + (_dashboardStats['private_teams'] ?? 0);

    return RefreshIndicator(
      onRefresh: _loadOverview,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          // Extended KPI 2-Column Grid (12+ Stats)
          GridView.count(
            crossAxisCount: 2,
            childAspectRatio: 1.35,
            crossAxisSpacing: 10,
            mainAxisSpacing: 10,
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            children: [
              _buildKpiCard(
                title: 'Total Students',
                value: '$students',
                icon: Icons.school_outlined,
                color: Colors.blue.shade700,
                bgColor: Colors.blue.shade50,
                onTap: () {
                  setState(() {
                    _userRoleFilter = 'STUDENT';
                    _currentIndex = 3;
                  });
                  _loadUsers(reset: true);
                },
              ),
              _buildKpiCard(
                title: 'Verified Faculty',
                value: '$verified',
                icon: Icons.verified_outlined,
                color: Colors.green.shade700,
                bgColor: Colors.green.shade50,
                onTap: () {
                  setState(() {
                    _userRoleFilter = 'TEACHER';
                    _currentIndex = 3;
                  });
                  _loadUsers(reset: true);
                },
              ),
              _buildKpiCard(
                title: 'Pending Applications',
                value: '$pending',
                icon: Icons.assignment_late_outlined,
                color: Colors.amber.shade700,
                bgColor: Colors.amber.shade50,
                onTap: () {
                  setState(() {
                    _appStatusFilter = 'PENDING';
                    _currentIndex = 1;
                  });
                  _loadApplications(reset: true);
                },
              ),
              _buildKpiCard(
                title: 'Open Reports',
                value: '$openReports',
                icon: Icons.flag_rounded,
                color: Colors.red.shade700,
                bgColor: Colors.red.shade50,
                onTap: () {
                  setState(() => _currentIndex = 4);
                  _loadReports();
                },
              ),
              _buildKpiCard(
                title: 'Institutions Verified',
                value: '$verifiedInstitutions',
                icon: Icons.account_balance_rounded,
                color: Colors.indigo.shade700,
                bgColor: Colors.indigo.shade50,
                onTap: () => setState(() => _currentIndex = 2),
              ),
              _buildKpiCard(
                title: 'Active Cohort Teams',
                value: '$teamsCount',
                icon: Icons.groups_rounded,
                color: Colors.cyan.shade700,
                bgColor: Colors.cyan.shade50,
              ),
              _buildKpiCard(
                title: 'Public Problems',
                value: '$publicProblems',
                icon: Icons.code_rounded,
                color: Colors.purple.shade700,
                bgColor: Colors.purple.shade50,
              ),
              _buildKpiCard(
                title: 'Public Quizzes',
                value: '$publicQuizzes',
                icon: Icons.quiz_rounded,
                color: Colors.amber.shade800,
                bgColor: Colors.amber.shade50,
              ),
              _buildKpiCard(
                title: 'Active This Week',
                value: '$active',
                icon: Icons.trending_up_rounded,
                color: Colors.teal.shade700,
                bgColor: Colors.teal.shade50,
              ),
              _buildKpiCard(
                title: 'Submissions Week',
                value: '$submissions',
                icon: Icons.send_rounded,
                color: Colors.deepOrange.shade700,
                bgColor: Colors.deepOrange.shade50,
              ),
              _buildKpiCard(
                title: 'Problems Solved',
                value: '$problemsSolved',
                icon: Icons.check_circle_rounded,
                color: Colors.green.shade800,
                bgColor: Colors.green.shade50,
              ),
              _buildKpiCard(
                title: 'Pending Inst. Req.',
                value: '${_dashboardStats['pending_institution_requests'] ?? 0}',
                icon: Icons.domain_verification_rounded,
                color: Colors.brown.shade700,
                bgColor: Colors.brown.shade50,
                onTap: () => setState(() => _currentIndex = 2),
              ),
            ],
          ),
          const SizedBox(height: 24),

          // Recent Admin Activity Header
          Row(
            children: [
              const Expanded(
                child: Text(
                  'Recent Admin Activity',
                  style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: Color(0xFF0F172A)),
                ),
              ),
              TextButton(
                onPressed: () => setState(() => _currentIndex = 5),
                child: const Text('View all'),
              ),
            ],
          ),
          const SizedBox(height: 8),

          // Last 5 Audit Log Entries
          if (_recentActivity.isEmpty)
            Card(
              elevation: 0,
              color: Colors.white,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
              child: const Padding(
                padding: EdgeInsets.all(20),
                child: Center(
                  child: Text(
                    'No recent admin activity.',
                    style: TextStyle(color: Colors.grey),
                  ),
                ),
              ),
            )
          else
            ..._recentActivity.map((actItem) {
              final act = actItem as Map<String, dynamic>;
              return _buildAuditLogCard(act);
            }),
          const SizedBox(height: 24),
        ],
      ),
    );
  }

  Widget _buildKpiCard({
    required String title,
    required String value,
    required IconData icon,
    required Color color,
    required Color bgColor,
    VoidCallback? onTap,
  }) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(16),
      child: Container(
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: Colors.grey.shade200),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withValues(alpha: 0.02),
              blurRadius: 4,
              offset: const Offset(0, 2),
            ),
          ],
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Container(
                  padding: const EdgeInsets.all(6),
                  decoration: BoxDecoration(
                    color: bgColor,
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Icon(icon, color: color, size: 20),
                ),
                if (onTap != null)
                  Icon(Icons.arrow_forward_ios_rounded, size: 12, color: Colors.grey.shade400),
              ],
            ),
            const SizedBox(height: 6),
            FittedBox(
              fit: BoxFit.scaleDown,
              alignment: Alignment.centerLeft,
              child: Text(
                value,
                style: const TextStyle(
                  fontSize: 22,
                  fontWeight: FontWeight.bold,
                  color: Color(0xFF0F172A),
                ),
              ),
            ),
            Text(
              title,
              style: TextStyle(
                fontSize: 12,
                color: Colors.grey.shade600,
                fontWeight: FontWeight.w500,
              ),
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
            ),
          ],
        ),
      ),
    );
  }

  // ============================================================
  // TAB 1: APPLICATIONS
  // ============================================================

  Widget _buildApplicationsTab() {
    return Column(
      children: [
        // Search & Filter Header
        Container(
          color: Colors.white,
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
          child: Column(
            children: [
              // Search Field
              TextField(
                controller: _appSearchController,
                decoration: InputDecoration(
                  hintText: 'Search name, email, institution...',
                  prefixIcon: const Icon(Icons.search, size: 20),
                  suffixIcon: _appSearchController.text.isNotEmpty
                      ? IconButton(
                          icon: const Icon(Icons.clear, size: 18),
                          onPressed: () {
                            _appSearchController.clear();
                            setState(() => _appSearchQuery = '');
                            _loadApplications(reset: true);
                          },
                        )
                      : null,
                  isDense: true,
                  contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(10),
                    borderSide: BorderSide(color: Colors.grey.shade300),
                  ),
                ),
                onChanged: (val) {
                  _appDebounce?.cancel();
                  _appDebounce = Timer(const Duration(milliseconds: 400), () {
                    setState(() => _appSearchQuery = val.trim());
                    _loadApplications(reset: true);
                  });
                },
              ),
              const SizedBox(height: 8),

              // Status Filter Chips
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: Row(
                  children: [
                    _buildAppFilterChip('PENDING', 'Pending', badgeCount: _pendingAppsCount),
                    const SizedBox(width: 8),
                    _buildAppFilterChip('NEEDS_INFO', 'Needs Info'),
                    const SizedBox(width: 8),
                    _buildAppFilterChip('APPROVED', 'Approved'),
                    const SizedBox(width: 8),
                    _buildAppFilterChip('REJECTED', 'Rejected'),
                    const SizedBox(width: 8),
                    _buildAppFilterChip('ALL', 'All'),
                  ],
                ),
              ),
            ],
          ),
        ),

        // Applications List
        Expanded(
          child: RefreshIndicator(
            onRefresh: () => _loadApplications(reset: true),
            child: _buildApplicationsBody(),
          ),
        ),
      ],
    );
  }

  Widget _buildAppFilterChip(String key, String label, {int badgeCount = 0}) {
    final isSelected = _appStatusFilter == key;
    return FilterChip(
      selected: isSelected,
      selectedColor: Colors.indigo.shade50,
      checkmarkColor: Colors.indigo,
      label: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            label,
            style: TextStyle(
              fontSize: 12,
              fontWeight: isSelected ? FontWeight.bold : FontWeight.normal,
              color: isSelected ? Colors.indigo.shade900 : Colors.grey.shade800,
            ),
          ),
          if (badgeCount > 0) ...[
            const SizedBox(width: 6),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
              decoration: BoxDecoration(
                color: Colors.amber.shade200,
                borderRadius: BorderRadius.circular(10),
              ),
              child: Text(
                '$badgeCount',
                style: TextStyle(
                  fontSize: 10,
                  fontWeight: FontWeight.bold,
                  color: Colors.amber.shade900,
                ),
              ),
            ),
          ],
        ],
      ),
      onSelected: (val) {
        if (!val && _appStatusFilter == key) return;
        setState(() => _appStatusFilter = key);
        _loadApplications(reset: true);
      },
    );
  }

  Widget _buildApplicationsBody() {
    if (_isLoadingApps) {
      return const Center(child: CircularProgressIndicator());
    }

    if (_errorApps != null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(Icons.error_outline_rounded, size: 48, color: Colors.red.shade400),
              const SizedBox(height: 12),
              Text(_errorApps!, textAlign: TextAlign.center, style: TextStyle(color: Colors.red.shade700)),
              const SizedBox(height: 16),
              ElevatedButton(onPressed: () => _loadApplications(reset: true), child: const Text('Retry')),
            ],
          ),
        ),
      );
    }

    if (_applications.isEmpty) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(32),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Container(
                padding: const EdgeInsets.all(24),
                decoration: BoxDecoration(
                  color: Colors.green.shade50,
                  shape: BoxShape.circle,
                ),
                child: Icon(Icons.check_circle_outline_rounded, size: 56, color: Colors.green.shade600),
              ),
              const SizedBox(height: 16),
              const Text(
                'No pending applications',
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold, color: Color(0xFF1E293B)),
              ),
              const SizedBox(height: 6),
              Text(
                'All educator onboarding requests have been reviewed.',
                style: TextStyle(fontSize: 13, color: Colors.grey.shade600),
              ),
            ],
          ),
        ),
      );
    }

    return ListView.separated(
      controller: _appScrollController,
      padding: const EdgeInsets.all(16),
      itemCount: _applications.length,
      separatorBuilder: (ctx, i) => const SizedBox(height: 14),
      itemBuilder: (context, index) {
        final app = _applications[index] as Map<String, dynamic>;
        final id = app['id']?.toString() ?? '';
        final name = app['applicant_name']?.toString() ?? 'Applicant';
        final email = app['applicant_email']?.toString() ?? '';
        final requestedRole = app['requested_role']?.toString() ?? 'ASSISTANT';
        final appStatus = app['status']?.toString() ?? 'PENDING';
        final age = app['age_at_application']?.toString() ?? 'N/A';
        final dob = app['date_of_birth_at_application']?.toString() ?? '';
        final institution = app['institution_name']?.toString() ?? 'Unknown Institution';
        final designation = app['designation']?.toString() ?? 'Educator';
        final expertise = app['subject_expertise']?.toString() ?? '';
        final createdAt = app['created_at']?.toString() ?? '';
        final formattedDate = createdAt.length >= 10 ? createdAt.substring(0, 10) : createdAt;
        final isProcessing = _processingIds.contains(id);
        final documents = (app['documents'] as List<dynamic>?) ?? [];

        final isProfessor = requestedRole.toUpperCase() == 'PROFESSOR';
        final isPending = appStatus.toUpperCase() == 'PENDING';
        final department = app['department_name']?.toString();
        final university = app['university_name']?.toString();
        final evidenceSummary = app['evidence_summary']?.toString() ?? '';
        final hasVerifiedEmail = app['has_verified_email'] == true;
        final adminFeedback = app['admin_feedback']?.toString();
        final canTakeAction = isPending || appStatus.toUpperCase() == 'NEEDS_INFO';

        return Card(
          elevation: 0,
          color: Colors.white,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(16),
            side: BorderSide(
              color: isPending ? Colors.amber.shade300 : Colors.grey.shade200,
              width: isPending ? 1.5 : 1.0,
            ),
          ),
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                // Top row with Avatar + Name & Email on separate lines
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    CircleAvatar(
                      radius: 20,
                      backgroundColor: Colors.amber.shade100,
                      child: Icon(
                        isProfessor ? Icons.school_rounded : Icons.assistant_rounded,
                        color: Colors.amber.shade900,
                        size: 20,
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          // Line 1: Name
                          Text(
                            name,
                            style: const TextStyle(
                              fontSize: 16,
                              fontWeight: FontWeight.bold,
                              color: Color(0xFF0F172A),
                            ),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                          const SizedBox(height: 2),
                          // Line 2: Email
                          Text(
                            email,
                            style: TextStyle(fontSize: 13, color: Colors.grey.shade700),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                          const SizedBox(height: 6),
                          // Role badge on its own line under the name
                          Wrap(
                            spacing: 8,
                            children: [
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                                decoration: BoxDecoration(
                                  color: isProfessor ? Colors.purple.shade50 : Colors.blue.shade50,
                                  borderRadius: BorderRadius.circular(6),
                                  border: Border.all(
                                    color: isProfessor ? Colors.purple.shade300 : Colors.blue.shade300,
                                  ),
                                ),
                                child: Text(
                                  requestedRole.toUpperCase(),
                                  style: TextStyle(
                                    fontSize: 11,
                                    fontWeight: FontWeight.bold,
                                    color: isProfessor ? Colors.purple.shade900 : Colors.blue.shade900,
                                  ),
                                ),
                              ),
                              if (appStatus.toUpperCase() == 'NEEDS_INFO')
                                Container(
                                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                                  decoration: BoxDecoration(
                                    color: Colors.amber.shade50,
                                    borderRadius: BorderRadius.circular(6),
                                    border: Border.all(color: Colors.amber.shade400),
                                  ),
                                  child: Text(
                                    'NEEDS INFO',
                                    style: TextStyle(
                                      fontSize: 11,
                                      fontWeight: FontWeight.bold,
                                      color: Colors.amber.shade900,
                                    ),
                                  ),
                                )
                              else if (!isPending)
                                Container(
                                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                                  decoration: BoxDecoration(
                                    color: appStatus == 'APPROVED' ? Colors.green.shade50 : Colors.red.shade50,
                                    borderRadius: BorderRadius.circular(6),
                                    border: Border.all(
                                      color: appStatus == 'APPROVED' ? Colors.green.shade300 : Colors.red.shade300,
                                    ),
                                  ),
                                  child: Text(
                                    appStatus.toUpperCase(),
                                    style: TextStyle(
                                      fontSize: 11,
                                      fontWeight: FontWeight.bold,
                                      color: appStatus == 'APPROVED' ? Colors.green.shade800 : Colors.red.shade800,
                                    ),
                                  ),
                                ),
                            ],
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 8),

                // Age & Applied Date in Wrap
                Wrap(
                  spacing: 12,
                  runSpacing: 4,
                  children: [
                    Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(Icons.cake_outlined, size: 13, color: Colors.grey.shade500),
                        const SizedBox(width: 4),
                        Flexible(
                          child: Text(
                            'Age: $age yrs ($dob)',
                            style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                      ],
                    ),
                    Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(Icons.calendar_today_outlined, size: 13, color: Colors.grey.shade500),
                        const SizedBox(width: 4),
                        Flexible(
                          child: Text(
                            'Applied: $formattedDate',
                            style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
                const SizedBox(height: 6),

                // Institution & Designation
                Row(
                  children: [
                    Icon(Icons.school_outlined, size: 14, color: Colors.grey.shade500),
                    const SizedBox(width: 4),
                    Expanded(
                      child: Text(
                        '$designation • $institution${university != null ? " ($university)" : ""}',
                        style: TextStyle(fontSize: 12, color: Colors.grey.shade700),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                  ],
                ),
                if (department != null && department.isNotEmpty) ...[
                  const SizedBox(height: 4),
                  Row(
                    children: [
                      Icon(Icons.account_balance_outlined, size: 14, color: Colors.grey.shade500),
                      const SizedBox(width: 4),
                      Expanded(
                        child: Text(
                          'Dept: $department',
                          style: TextStyle(fontSize: 12, color: Colors.grey.shade700),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ),
                    ],
                  ),
                ],
                // Evidence Summary
                const SizedBox(height: 4),
                Row(
                  children: [
                    Icon(
                      hasVerifiedEmail ? Icons.verified_user : Icons.badge_outlined,
                      size: 14,
                      color: hasVerifiedEmail ? const Color(0xFF10B981) : Colors.grey.shade500,
                    ),
                    const SizedBox(width: 4),
                    Expanded(
                      child: Text(
                        evidenceSummary.isNotEmpty
                            ? evidenceSummary
                            : (hasVerifiedEmail ? 'Institution email verified' : (documents.isNotEmpty ? 'Documents attached: ${documents.length}' : 'Evidence: Not provided')),
                        style: TextStyle(
                          fontSize: 12,
                          color: hasVerifiedEmail ? const Color(0xFF059669) : Colors.grey.shade700,
                          fontWeight: hasVerifiedEmail ? FontWeight.w600 : FontWeight.normal,
                        ),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                  ],
                ),
                if (adminFeedback != null && adminFeedback.isNotEmpty) ...[
                  const SizedBox(height: 6),
                  Container(
                    padding: const EdgeInsets.all(8),
                    decoration: BoxDecoration(
                      color: const Color(0xFFFFFBEB),
                      borderRadius: BorderRadius.circular(6),
                      border: Border.all(color: const Color(0xFFFDE68A)),
                    ),
                    child: Text(
                      'Information Request: $adminFeedback',
                      style: const TextStyle(fontSize: 11, color: Color(0xFF92400E)),
                    ),
                  ),
                ],
                if (expertise.isNotEmpty) ...[
                  const SizedBox(height: 4),
                  Row(
                    children: [
                      Icon(Icons.menu_book_outlined, size: 14, color: Colors.grey.shade500),
                      const SizedBox(width: 4),
                      Expanded(
                        child: Text(
                          'Expertise: $expertise',
                          style: TextStyle(fontSize: 12, color: Colors.grey.shade700),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ),
                    ],
                  ),
                ],

                // Document Chips
                if (documents.isNotEmpty) ...[
                  const SizedBox(height: 10),
                  ...documents.map((docItem) {
                    final docMap = docItem as Map<String, dynamic>;
                    final filename = docMap['original_filename']?.toString() ?? 'Document';
                    final docType = _formatDocType(docMap['document_type']?.toString());
                    final sizeStr = _formatDocSize(docMap['size_bytes']);
                    final isDeleted = docMap['is_deleted'] == true || docMap['deleted_at'] != null;

                    return Container(
                      margin: const EdgeInsets.only(bottom: 6),
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                      decoration: BoxDecoration(
                        color: isDeleted ? Colors.grey.shade100 : Colors.purple.shade50,
                        borderRadius: BorderRadius.circular(8),
                        border: Border.all(
                          color: isDeleted ? Colors.grey.shade300 : Colors.purple.shade200,
                        ),
                      ),
                      child: Row(
                        children: [
                          Icon(
                            filename.toLowerCase().endsWith('.pdf')
                                ? Icons.picture_as_pdf_rounded
                                : Icons.image_rounded,
                            size: 18,
                            color: isDeleted ? Colors.grey : Colors.purple.shade700,
                          ),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  '$docType • $filename',
                                  style: TextStyle(
                                    fontSize: 12,
                                    fontWeight: FontWeight.w600,
                                    color: isDeleted ? Colors.grey.shade600 : const Color(0xFF1E293B),
                                  ),
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                ),
                                Text(
                                  isDeleted ? 'Deleted after review' : sizeStr,
                                  style: TextStyle(
                                    fontSize: 11,
                                    color: isDeleted ? Colors.orange.shade800 : Colors.grey.shade600,
                                    fontStyle: isDeleted ? FontStyle.italic : FontStyle.normal,
                                  ),
                                ),
                              ],
                            ),
                          ),
                          if (!isDeleted)
                            TextButton.icon(
                              onPressed: () => _viewDocument(id, docMap),
                              style: TextButton.styleFrom(
                                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                                minimumSize: Size.zero,
                                tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                              ),
                              icon: const Icon(Icons.visibility_outlined, size: 14),
                              label: const Text('View document', style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold)),
                            ),
                        ],
                      ),
                    );
                  }),
                ],

                // Action Buttons for Pending or Needs Info
                if (canTakeAction) ...[
                  const SizedBox(height: 12),
                  Wrap(
                    alignment: WrapAlignment.end,
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      if (isProcessing)
                        const Padding(
                          padding: EdgeInsets.symmetric(horizontal: 16),
                          child: SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2)),
                        )
                      else ...[
                        OutlinedButton.icon(
                          onPressed: () => _handleRejectApplication(id),
                          style: OutlinedButton.styleFrom(
                            foregroundColor: Colors.red.shade700,
                            side: BorderSide(color: Colors.red.shade300),
                            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                          ),
                          icon: const Icon(Icons.close_rounded, size: 16),
                          label: const Text('Reject', style: TextStyle(fontSize: 12)),
                        ),
                        OutlinedButton.icon(
                          onPressed: () => _handleRequestInfoApplication(id),
                          style: OutlinedButton.styleFrom(
                            foregroundColor: Colors.amber.shade900,
                            side: BorderSide(color: Colors.amber.shade400),
                            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                          ),
                          icon: const Icon(Icons.help_outline_rounded, size: 16),
                          label: const Text('Request Info', style: TextStyle(fontSize: 12)),
                        ),
                        FilledButton.icon(
                          onPressed: () => _handleApproveApplication(id),
                          style: FilledButton.styleFrom(
                            backgroundColor: const Color(0xFF10B981),
                            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                          ),
                          icon: const Icon(Icons.check_rounded, size: 16),
                          label: const Text('Approve', style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold)),
                        ),
                      ],
                    ],
                  ),
                ],
              ],
            ),
          ),
        );
      },
    );
  }

  // ============================================================
  // TAB 2: FACULTY
  // ============================================================

  Widget _buildFacultyTab() {
    return Column(
      children: [
        // Search & Filter Header
        Container(
          color: Colors.white,
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
          child: Column(
            children: [
              // Search Field
              TextField(
                controller: _facultySearchController,
                decoration: InputDecoration(
                  hintText: 'Search faculty name, email, institution...',
                  prefixIcon: const Icon(Icons.search, size: 20),
                  suffixIcon: _facultySearchController.text.isNotEmpty
                      ? IconButton(
                          icon: const Icon(Icons.clear, size: 18),
                          onPressed: () {
                            _facultySearchController.clear();
                            setState(() => _facultySearchQuery = '');
                            _loadEducators(reset: true);
                          },
                        )
                      : null,
                  isDense: true,
                  contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(10),
                    borderSide: BorderSide(color: Colors.grey.shade300),
                  ),
                ),
                onChanged: (val) {
                  _facultyDebounce?.cancel();
                  _facultyDebounce = Timer(const Duration(milliseconds: 400), () {
                    setState(() => _facultySearchQuery = val.trim());
                    _loadEducators(reset: true);
                  });
                },
              ),
              const SizedBox(height: 8),

              // Status Filter Chips
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: Row(
                  children: [
                    _buildFacultyFilterChip('VERIFIED', 'Verified'),
                    const SizedBox(width: 8),
                    _buildFacultyFilterChip('PENDING', 'Pending'),
                    const SizedBox(width: 8),
                    _buildFacultyFilterChip('REVOKED', 'Revoked'),
                    const SizedBox(width: 8),
                    _buildFacultyFilterChip('REMOVED', 'Removed'),
                    const SizedBox(width: 8),
                    _buildFacultyFilterChip('ALL', 'All'),
                  ],
                ),
              ),
              const SizedBox(height: 6),

              // Sort Row
              Row(
                children: [
                  Text('Sort by: ', style: TextStyle(fontSize: 12, color: Colors.grey.shade600)),
                  const SizedBox(width: 4),
                  DropdownButton<String>(
                    value: _facultySort,
                    isDense: true,
                    underline: const SizedBox.shrink(),
                    style: TextStyle(fontSize: 12, color: Colors.indigo.shade900, fontWeight: FontWeight.bold),
                    items: const [
                      DropdownMenuItem(value: 'newest', child: Text('Newest')),
                      DropdownMenuItem(value: 'name_asc', child: Text('Name A-Z')),
                      DropdownMenuItem(value: 'most_mentees', child: Text('Most Mentees')),
                    ],
                    onChanged: (val) {
                      if (val != null) {
                        setState(() => _facultySort = val);
                        _loadEducators(reset: true);
                      }
                    },
                  ),
                ],
              ),
            ],
          ),
        ),

        // Faculty List
        Expanded(
          child: RefreshIndicator(
            onRefresh: () => _loadEducators(reset: true),
            child: _buildFacultyBody(),
          ),
        ),
      ],
    );
  }

  Widget _buildFacultyFilterChip(String key, String label) {
    final isSelected = _facultyStatusFilter == key;
    return FilterChip(
      selected: isSelected,
      selectedColor: Colors.indigo.shade50,
      checkmarkColor: Colors.indigo,
      label: Text(
        label,
        style: TextStyle(
          fontSize: 12,
          fontWeight: isSelected ? FontWeight.bold : FontWeight.normal,
          color: isSelected ? Colors.indigo.shade900 : Colors.grey.shade800,
        ),
      ),
      onSelected: (val) {
        if (!val && _facultyStatusFilter == key) return;
        setState(() => _facultyStatusFilter = key);
        _loadEducators(reset: true);
      },
    );
  }

  Widget _buildFacultyBody() {
    if (_isLoadingFaculty) {
      return const Center(child: CircularProgressIndicator());
    }

    if (_errorFaculty != null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(Icons.error_outline_rounded, size: 48, color: Colors.red.shade400),
              const SizedBox(height: 12),
              Text(_errorFaculty!, textAlign: TextAlign.center, style: TextStyle(color: Colors.red.shade700)),
              const SizedBox(height: 16),
              ElevatedButton(onPressed: () => _loadEducators(reset: true), child: const Text('Retry')),
            ],
          ),
        ),
      );
    }

    if (_educators.isEmpty) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(32),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Container(
                padding: const EdgeInsets.all(24),
                decoration: BoxDecoration(
                  color: Colors.green.shade50,
                  shape: BoxShape.circle,
                ),
                child: Icon(Icons.school_outlined, size: 56, color: Colors.green.shade600),
              ),
              const SizedBox(height: 16),
              const Text(
                'No faculty accounts found',
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold, color: Color(0xFF1E293B)),
              ),
              const SizedBox(height: 6),
              Text(
                'Try adjusting your search query or status filter.',
                style: TextStyle(fontSize: 13, color: Colors.grey.shade600),
              ),
            ],
          ),
        ),
      );
    }

    return ListView.separated(
      controller: _facultyScrollController,
      padding: const EdgeInsets.all(16),
      itemCount: _educators.length,
      separatorBuilder: (ctx, i) => const SizedBox(height: 12),
      itemBuilder: (context, index) {
        final edu = _educators[index] as Map<String, dynamic>;
        final id = edu['id']?.toString() ?? edu['teacher_id']?.toString() ?? edu['user_id']?.toString() ?? '';
        final name = edu['name']?.toString() ?? 'Faculty Member';
        final email = edu['email']?.toString() ?? '';
        final role = edu['role']?.toString() ?? 'PROFESSOR';
        final status = edu['status']?.toString() ?? (edu['is_verified'] == true ? 'VERIFIED' : 'PENDING');
        final institution = edu['institution']?.toString() ?? 'Unknown Institution';
        final mentees = edu['approved_mentees_count'] ?? edu['mentees_count'] ?? 0;

        final isProfessor = role.toUpperCase() == 'PROFESSOR';
        final isVerified = status.toUpperCase() == 'VERIFIED';
        final isRemoved = status.toUpperCase() == 'REMOVED';

        return Card(
          elevation: 0,
          color: Colors.white,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(16),
            side: BorderSide(
              color: isVerified
                  ? const Color(0xFFE2E8F0)
                  : isRemoved
                      ? Colors.red.shade200
                      : Colors.amber.shade300,
              width: isVerified ? 1 : 1.5,
            ),
          ),
          child: InkWell(
            borderRadius: BorderRadius.circular(16),
            onTap: () async {
              final refreshed = await Navigator.of(context).push<bool>(
                MaterialPageRoute(
                  builder: (_) => FacultyDetailPage(teacherId: id, initialName: name),
                ),
              );
              if (refreshed == true) {
                _loadEducators(reset: true);
                _loadOverview();
              }
            },
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  CircleAvatar(
                    radius: 22,
                    backgroundColor: isVerified
                        ? Colors.green.shade100
                        : isRemoved
                            ? Colors.red.shade100
                            : Colors.amber.shade100,
                    child: Text(
                      name.isNotEmpty ? name[0].toUpperCase() : 'F',
                      style: TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.bold,
                        color: isVerified
                            ? Colors.green.shade800
                            : isRemoved
                                ? Colors.red.shade800
                                : Colors.amber.shade900,
                      ),
                    ),
                  ),
                  const SizedBox(width: 14),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        // Name: full name visible with maxLines: 2
                        Text(
                          name,
                          style: const TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.bold,
                            color: Color(0xFF0F172A),
                          ),
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                        ),
                        const SizedBox(height: 2),
                        // Email with ellipsis
                        Text(
                          email,
                          style: TextStyle(fontSize: 13, color: Colors.grey.shade700),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                        const SizedBox(height: 6),
                        // Badges on their own row
                        Wrap(
                          spacing: 8,
                          runSpacing: 4,
                          children: [
                            Container(
                              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                              decoration: BoxDecoration(
                                color: isProfessor ? Colors.purple.shade50 : Colors.blue.shade50,
                                borderRadius: BorderRadius.circular(6),
                                border: Border.all(
                                  color: isProfessor ? Colors.purple.shade300 : Colors.blue.shade300,
                                ),
                              ),
                              child: Text(
                                role.toUpperCase(),
                                style: TextStyle(
                                  fontSize: 10,
                                  fontWeight: FontWeight.bold,
                                  color: isProfessor ? Colors.purple.shade900 : Colors.blue.shade900,
                                ),
                              ),
                            ),
                            Container(
                              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                              decoration: BoxDecoration(
                                color: isVerified
                                    ? Colors.green.shade50
                                    : isRemoved
                                        ? Colors.red.shade50
                                        : Colors.amber.shade50,
                                borderRadius: BorderRadius.circular(6),
                                border: Border.all(
                                  color: isVerified
                                      ? Colors.green.shade300
                                      : isRemoved
                                          ? Colors.red.shade300
                                          : Colors.amber.shade400,
                                ),
                              ),
                              child: Text(
                                status.toUpperCase(),
                                style: TextStyle(
                                  fontSize: 10,
                                  fontWeight: FontWeight.bold,
                                  color: isVerified
                                      ? Colors.green.shade800
                                      : isRemoved
                                          ? Colors.red.shade800
                                          : Colors.amber.shade900,
                                ),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 6),
                        // Institution
                        Row(
                          children: [
                            Icon(Icons.school_outlined, size: 14, color: Colors.grey.shade500),
                            const SizedBox(width: 4),
                            Expanded(
                              child: Text(
                                institution,
                                style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 4),
                        // Mentee Count
                        Row(
                          children: [
                            Icon(Icons.people_alt_outlined, size: 14, color: Colors.grey.shade600),
                            const SizedBox(width: 4),
                            Text(
                              '$mentees Mentees',
                              style: TextStyle(
                                fontSize: 12,
                                fontWeight: FontWeight.w600,
                                color: Colors.grey.shade800,
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 8),
                  Icon(Icons.chevron_right_rounded, color: Colors.grey.shade400),
                ],
              ),
            ),
          ),
        );
      },
    );
  }

  // ============================================================
  // TAB 3: USERS DIRECTORY & MODERATION
  // ============================================================

  Widget _buildUsersTab() {
    return Column(
      children: [
        // Mode Selector: All Users vs Faculty Profiles
        Container(
          color: Colors.white,
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
          child: Row(
            children: [
              Expanded(
                child: SegmentedButton<int>(
                  segments: const [
                    ButtonSegment(value: 0, label: Text('All Users'), icon: Icon(Icons.people_outline_rounded, size: 16)),
                    ButtonSegment(value: 1, label: Text('Faculty Profiles'), icon: Icon(Icons.school_outlined, size: 16)),
                  ],
                  selected: {_userViewMode},
                  onSelectionChanged: (newSelection) {
                    setState(() => _userViewMode = newSelection.first);
                  },
                ),
              ),
            ],
          ),
        ),

        // If faculty profiles mode, render _buildFacultyTab() directly
        if (_userViewMode == 1)
          Expanded(child: _buildFacultyTab())
        else ...[
          // Search & Filters Header
          Container(
            color: Colors.white,
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
            child: Column(
              children: [
                TextField(
                  controller: _userSearchController,
                  decoration: InputDecoration(
                    hintText: 'Search by name, email, or username...',
                    prefixIcon: const Icon(Icons.search_rounded, size: 20),
                    suffixIcon: _userSearchQuery.isNotEmpty
                        ? IconButton(
                            icon: const Icon(Icons.clear_rounded, size: 18),
                            onPressed: () {
                              _userSearchController.clear();
                              setState(() => _userSearchQuery = '');
                              _loadUsers(reset: true);
                            },
                          )
                        : null,
                    isDense: true,
                    contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
                  ),
                  onChanged: _onUserSearchChanged,
                ),
                const SizedBox(height: 8),
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: Row(
                    children: [
                      const Text('Role: ', style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: Colors.grey)),
                      ...['ALL', 'STUDENT', 'TEACHER', 'ADMIN'].map((r) {
                        final isSel = _userRoleFilter == r;
                        return Padding(
                          padding: const EdgeInsets.only(right: 6),
                          child: FilterChip(
                            label: Text(r, style: TextStyle(fontSize: 11, color: isSel ? Colors.white : Colors.black87)),
                            selected: isSel,
                            selectedColor: Colors.indigo.shade700,
                            onSelected: (val) {
                              setState(() => _userRoleFilter = r);
                              _loadUsers(reset: true);
                            },
                          ),
                        );
                      }),
                      const SizedBox(width: 8),
                      const Text('Status: ', style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: Colors.grey)),
                      ...['ALL', 'ACTIVE', 'SUSPENDED', 'BANNED'].map((s) {
                        final isSel = _userStatusFilter == s;
                        return Padding(
                          padding: const EdgeInsets.only(right: 6),
                          child: FilterChip(
                            label: Text(s, style: TextStyle(fontSize: 11, color: isSel ? Colors.white : Colors.black87)),
                            selected: isSel,
                            selectedColor: s == 'ACTIVE'
                                ? Colors.green.shade700
                                : (s == 'SUSPENDED' ? Colors.orange.shade800 : Colors.red.shade700),
                            onSelected: (val) {
                              setState(() => _userStatusFilter = s);
                              _loadUsers(reset: true);
                            },
                          ),
                        );
                      }),
                    ],
                  ),
                ),
              ],
            ),
          ),

          // Users List
          Expanded(
            child: _isLoadingUsers && _users.isEmpty
                ? const Center(child: CircularProgressIndicator())
                : _errorUsers != null && _users.isEmpty
                    ? Center(
                        child: Column(
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            Icon(Icons.error_outline_rounded, size: 48, color: Colors.red.shade400),
                            const SizedBox(height: 12),
                            Text(_errorUsers!, style: TextStyle(color: Colors.red.shade700)),
                            const SizedBox(height: 12),
                            ElevatedButton(onPressed: () => _loadUsers(reset: true), child: const Text('Retry')),
                          ],
                        ),
                      )
                    : _users.isEmpty
                        ? const Center(
                            child: Text('No users match the search criteria.', style: TextStyle(color: Colors.grey)),
                          )
                        : RefreshIndicator(
                            onRefresh: () => _loadUsers(reset: true),
                            child: ListView.builder(
                              controller: _userScrollController,
                              padding: const EdgeInsets.all(12),
                              itemCount: _users.length + (_userPage < _userTotalPages ? 1 : 0),
                              itemBuilder: (ctx, idx) {
                                if (idx == _users.length) {
                                  return const Center(
                                    child: Padding(padding: EdgeInsets.all(16), child: CircularProgressIndicator()),
                                  );
                                }

                                final u = _users[idx] as Map<String, dynamic>;
                                final uid = u['id']?.toString() ?? '';
                                final name = u['name']?.toString() ?? u['username']?.toString() ?? 'User';
                                final email = u['email']?.toString() ?? '';
                                final role = u['role']?.toString() ?? 'STUDENT';
                                final status = u['status']?.toString() ?? 'ACTIVE';

                                Color statusColor = Colors.green;
                                if (status == 'SUSPENDED') statusColor = Colors.orange;
                                if (status == 'BANNED') statusColor = Colors.red;

                                return Card(
                                  margin: const EdgeInsets.only(bottom: 8),
                                  elevation: 0,
                                  shape: RoundedRectangleBorder(
                                    borderRadius: BorderRadius.circular(12),
                                    side: BorderSide(color: Colors.grey.shade200),
                                  ),
                                  child: ListTile(
                                    leading: CircleAvatar(
                                      backgroundColor: Colors.indigo.shade50,
                                      child: Text(
                                        name.isNotEmpty ? name[0].toUpperCase() : 'U',
                                        style: TextStyle(fontWeight: FontWeight.bold, color: Colors.indigo.shade800),
                                      ),
                                    ),
                                    title: Row(
                                      children: [
                                        Expanded(
                                          child: Text(
                                            name,
                                            style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
                                            maxLines: 1,
                                            overflow: TextOverflow.ellipsis,
                                          ),
                                        ),
                                        Container(
                                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                                          decoration: BoxDecoration(
                                            color: statusColor.withValues(alpha: 0.1),
                                            borderRadius: BorderRadius.circular(6),
                                            border: Border.all(color: statusColor.withValues(alpha: 0.3)),
                                          ),
                                          child: Text(
                                            status,
                                            style: TextStyle(fontSize: 10, fontWeight: FontWeight.bold, color: statusColor),
                                          ),
                                        ),
                                      ],
                                    ),
                                    subtitle: Column(
                                      crossAxisAlignment: CrossAxisAlignment.start,
                                      children: [
                                        Text(email, style: TextStyle(fontSize: 12, color: Colors.grey.shade600)),
                                        const SizedBox(height: 2),
                                        Container(
                                          padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 1),
                                          decoration: BoxDecoration(
                                            color: Colors.grey.shade100,
                                            borderRadius: BorderRadius.circular(4),
                                          ),
                                          child: Text(
                                            role,
                                            style: TextStyle(fontSize: 10, color: Colors.grey.shade800, fontWeight: FontWeight.w600),
                                          ),
                                        ),
                                      ],
                                    ),
                                    trailing: const Icon(Icons.chevron_right_rounded, color: Colors.grey),
                                    onTap: () => _showUserDetailSheet(uid),
                                  ),
                                );
                              },
                            ),
                          ),
          ),
        ],
      ],
    );
  }

  // ============================================================
  // TAB 4: TRUST & SAFETY MODERATION REPORTS
  // ============================================================

  Widget _buildReportsTab() {
    return Column(
      children: [
        // Filter bar
        Container(
          color: Colors.white,
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: Row(
                  children: [
                    const Text('Status: ', style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: Colors.grey)),
                    ...['ALL', 'PENDING', 'UNDER_REVIEW', 'RESOLVED', 'REJECTED'].map((s) {
                      final isSel = _reportStatusFilter == s;
                      return Padding(
                        padding: const EdgeInsets.only(right: 6),
                        child: FilterChip(
                          label: Text(s, style: TextStyle(fontSize: 11, color: isSel ? Colors.white : Colors.black87)),
                          selected: isSel,
                          selectedColor: Colors.indigo.shade700,
                          onSelected: (val) {
                            setState(() => _reportStatusFilter = s);
                            _loadReports();
                          },
                        ),
                      );
                    }),
                  ],
                ),
              ),
              const SizedBox(height: 6),
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: Row(
                  children: [
                    const Text('Type: ', style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: Colors.grey)),
                    ...['ALL', 'PROBLEM', 'QUIZ', 'TEAM', 'USER', 'FACULTY'].map((t) {
                      final isSel = _reportTargetFilter == t;
                      return Padding(
                        padding: const EdgeInsets.only(right: 6),
                        child: FilterChip(
                          label: Text(t, style: TextStyle(fontSize: 11, color: isSel ? Colors.white : Colors.black87)),
                          selected: isSel,
                          selectedColor: Colors.purple.shade700,
                          onSelected: (val) {
                            setState(() => _reportTargetFilter = t);
                            _loadReports();
                          },
                        ),
                      );
                    }),
                  ],
                ),
              ),
            ],
          ),
        ),

        // Reports List
        Expanded(
          child: _isLoadingReports
              ? const Center(child: CircularProgressIndicator())
              : _errorReports != null
                  ? Center(
                      child: Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Icon(Icons.error_outline_rounded, size: 48, color: Colors.red.shade400),
                          const SizedBox(height: 12),
                          Text(_errorReports!, style: TextStyle(color: Colors.red.shade700)),
                          const SizedBox(height: 12),
                          ElevatedButton(onPressed: _loadReports, child: const Text('Retry')),
                        ],
                      ),
                    )
                  : _reports.isEmpty
                      ? const Center(
                          child: Text('No moderation reports match the filter.', style: TextStyle(color: Colors.grey)),
                        )
                      : RefreshIndicator(
                          onRefresh: _loadReports,
                          child: ListView.builder(
                            padding: const EdgeInsets.all(12),
                            itemCount: _reports.length,
                            itemBuilder: (ctx, idx) {
                              final rep = _reports[idx] as Map<String, dynamic>;
                              final repId = rep['id']?.toString() ?? '';
                              final targetType = rep['target_type']?.toString() ?? 'CONTENT';
                              final targetTitle = rep['target_title']?.toString() ?? 'Target Item';
                              final category = rep['category']?.toString() ?? 'GENERAL';
                              final desc = rep['description']?.toString() ?? '';
                              final status = rep['status']?.toString() ?? 'PENDING';
                              final reporterName = rep['reporter_name']?.toString() ?? 'Student';
                              final createdAt = _formatRelativeTime(rep['created_at']?.toString());
                              final adminAction = rep['admin_action']?.toString();
                              final adminNotes = rep['admin_notes']?.toString();

                              Color statusColor = Colors.amber.shade800;
                              if (status == 'UNDER_REVIEW') statusColor = Colors.blue.shade700;
                              if (status == 'RESOLVED') statusColor = Colors.green.shade700;
                              if (status == 'REJECTED') statusColor = Colors.grey.shade600;

                              return Card(
                                margin: const EdgeInsets.only(bottom: 12),
                                elevation: 0,
                                shape: RoundedRectangleBorder(
                                  borderRadius: BorderRadius.circular(14),
                                  side: BorderSide(color: Colors.grey.shade200),
                                ),
                                child: Padding(
                                  padding: const EdgeInsets.all(14),
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      // Badges Row
                                      Row(
                                        children: [
                                          Container(
                                            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                                            decoration: BoxDecoration(
                                              color: Colors.purple.shade50,
                                              borderRadius: BorderRadius.circular(6),
                                            ),
                                            child: Text(
                                              targetType,
                                              style: TextStyle(fontSize: 10, fontWeight: FontWeight.bold, color: Colors.purple.shade800),
                                            ),
                                          ),
                                          const SizedBox(width: 6),
                                          Container(
                                            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                                            decoration: BoxDecoration(
                                              color: Colors.red.shade50,
                                              borderRadius: BorderRadius.circular(6),
                                            ),
                                            child: Text(
                                              category,
                                              style: TextStyle(fontSize: 10, fontWeight: FontWeight.bold, color: Colors.red.shade800),
                                            ),
                                          ),
                                          const Spacer(),
                                          Container(
                                            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                                            decoration: BoxDecoration(
                                              color: statusColor.withValues(alpha: 0.1),
                                              borderRadius: BorderRadius.circular(6),
                                            ),
                                            child: Text(
                                              status,
                                              style: TextStyle(fontSize: 10, fontWeight: FontWeight.bold, color: statusColor),
                                            ),
                                          ),
                                        ],
                                      ),
                                      const SizedBox(height: 10),
                                      Text(
                                        targetTitle,
                                        style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
                                      ),
                                      const SizedBox(height: 4),
                                      Text(
                                        'Reported by $reporterName • $createdAt',
                                        style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                                      ),
                                      const SizedBox(height: 8),
                                      Container(
                                        width: double.infinity,
                                        padding: const EdgeInsets.all(10),
                                        decoration: BoxDecoration(
                                          color: const Color(0xFFF8FAFC),
                                          borderRadius: BorderRadius.circular(8),
                                          border: Border.all(color: Colors.grey.shade200),
                                        ),
                                        child: Text(
                                          desc,
                                          style: const TextStyle(fontSize: 12, height: 1.3),
                                        ),
                                      ),
                                      if (adminAction != null || adminNotes != null) ...[
                                        const SizedBox(height: 8),
                                        Text(
                                          'Resolution: ${adminAction ?? ''} ${adminNotes != null ? '• $adminNotes' : ''}',
                                          style: TextStyle(fontSize: 11, fontStyle: FontStyle.italic, color: Colors.grey.shade700),
                                        ),
                                      ],
                                      const SizedBox(height: 12),

                                      // Actions
                                      if (status == 'PENDING' || status == 'UNDER_REVIEW')
                                        Row(
                                          mainAxisAlignment: MainAxisAlignment.end,
                                          children: [
                                            if (status == 'PENDING') ...[
                                              OutlinedButton(
                                                onPressed: () => _reviewReport(repId),
                                                style: OutlinedButton.styleFrom(
                                                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                                                  minimumSize: Size.zero,
                                                  tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                                                ),
                                                child: const Text('Review', style: TextStyle(fontSize: 12)),
                                              ),
                                              const SizedBox(width: 8),
                                            ],
                                            OutlinedButton(
                                              onPressed: () => _showRejectReportDialog(rep),
                                              style: OutlinedButton.styleFrom(
                                                foregroundColor: Colors.grey.shade700,
                                                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                                                minimumSize: Size.zero,
                                                tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                                              ),
                                              child: const Text('Reject', style: TextStyle(fontSize: 12)),
                                            ),
                                            const SizedBox(width: 8),
                                            FilledButton(
                                              onPressed: () => _showResolveReportDialog(rep),
                                              style: FilledButton.styleFrom(
                                                backgroundColor: Colors.indigo.shade700,
                                                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                                                minimumSize: Size.zero,
                                                tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                                              ),
                                              child: const Text('Resolve Action', style: TextStyle(fontSize: 12)),
                                            ),
                                          ],
                                        ),
                                    ],
                                  ),
                                ),
                              );
                            },
                          ),
                        ),
        ),
      ],
    );
  }

  // ============================================================
  // TAB 3: ADMIN PROFILE
  // ============================================================

  Widget _buildProfileTab() {
    if (_isLoadingProfile) {
      return const Center(child: CircularProgressIndicator());
    }

    if (_errorProfile != null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(Icons.error_outline_rounded, size: 48, color: Colors.red.shade400),
              const SizedBox(height: 12),
              Text(_errorProfile!, textAlign: TextAlign.center, style: TextStyle(color: Colors.red.shade700)),
              const SizedBox(height: 16),
              ElevatedButton(onPressed: _loadAdminProfileAndAudit, child: const Text('Retry')),
            ],
          ),
        ),
      );
    }

    final name = _adminProfile['name']?.toString() ?? 'Admin';
    final email = _adminProfile['email']?.toString() ?? '';
    final role = _adminProfile['role']?.toString() ?? 'ADMIN';
    final joined = _adminProfile['created_at']?.toString() ?? '';
    final actionsCount = _adminProfile['actions_this_month'] ?? 0;

    return RefreshIndicator(
      onRefresh: _loadAdminProfileAndAudit,
      child: ListView(
        controller: _auditScrollController,
        padding: const EdgeInsets.all(16),
        children: [
          // Profile Card
          Card(
            elevation: 0,
            color: Colors.white,
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(16),
              side: BorderSide(color: Colors.grey.shade200),
            ),
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                children: [
                  CircleAvatar(
                    radius: 32,
                    backgroundColor: Colors.indigo.shade100,
                    child: Text(
                      name.isNotEmpty ? name[0].toUpperCase() : 'A',
                      style: TextStyle(
                        fontSize: 26,
                        fontWeight: FontWeight.bold,
                        color: Colors.indigo.shade800,
                      ),
                    ),
                  ),
                  const SizedBox(height: 10),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      Flexible(
                        child: Text(
                          name,
                          style: const TextStyle(
                            fontSize: 18,
                            fontWeight: FontWeight.bold,
                            color: Color(0xFF0F172A),
                          ),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ),
                      IconButton(
                        icon: const Icon(Icons.edit_outlined, size: 18, color: Colors.indigo),
                        tooltip: 'Edit Name',
                        onPressed: _showEditNameDialog,
                      ),
                    ],
                  ),
                  Text(
                    email,
                    style: TextStyle(fontSize: 13, color: Colors.grey.shade600),
                  ),
                  const SizedBox(height: 8),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                    decoration: BoxDecoration(
                      color: Colors.indigo.shade50,
                      borderRadius: BorderRadius.circular(8),
                      border: Border.all(color: Colors.indigo.shade200),
                    ),
                    child: Text(
                      role.toUpperCase(),
                      style: TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.bold,
                        color: Colors.indigo.shade900,
                      ),
                    ),
                  ),
                  const SizedBox(height: 12),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                    children: [
                      Column(
                        children: [
                          Text('Joined', style: TextStyle(fontSize: 11, color: Colors.grey.shade500)),
                          const SizedBox(height: 2),
                          Text(
                            joined.length >= 10 ? joined.substring(0, 10) : 'N/A',
                            style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
                          ),
                        ],
                      ),
                      Container(height: 24, width: 1, color: Colors.grey.shade300),
                      Column(
                        children: [
                          Text('This Month', style: TextStyle(fontSize: 11, color: Colors.grey.shade500)),
                          const SizedBox(height: 2),
                          Text(
                            '$actionsCount actions',
                            style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: Colors.indigo),
                          ),
                        ],
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 20),

          // Audit Log Section
          const Text(
            'Admin Audit Log',
            style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: Color(0xFF0F172A)),
          ),
          const SizedBox(height: 8),

          if (_auditLogs.isEmpty)
            Card(
              elevation: 0,
              color: Colors.white,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
              child: const Padding(
                padding: EdgeInsets.all(24),
                child: Center(
                  child: Text('No audit logs recorded yet.', style: TextStyle(color: Colors.grey)),
                ),
              ),
            )
          else ...[
            ..._auditLogs.map((logItem) {
              final log = logItem as Map<String, dynamic>;
              return _buildAuditLogCard(log);
            }),
            if (_isLoadingAuditMore)
              const Padding(
                padding: EdgeInsets.all(16),
                child: Center(child: CircularProgressIndicator()),
              ),
          ],
          const SizedBox(height: 20),

          // Logout Button
          SizedBox(
            width: double.infinity,
            child: OutlinedButton.icon(
              onPressed: _handleLogout,
              style: OutlinedButton.styleFrom(
                foregroundColor: Colors.red,
                side: const BorderSide(color: Colors.red),
                padding: const EdgeInsets.symmetric(vertical: 12),
              ),
              icon: const Icon(Icons.logout, size: 18),
              label: const Text('Logout of Admin Panel', style: TextStyle(fontWeight: FontWeight.bold)),
            ),
          ),
          const SizedBox(height: 24),
        ],
      ),
    );
  }

  Widget _buildAuditLogCard(Map<String, dynamic> log) {
    final action = log['action']?.toString() ?? 'ACTION';
    final targetType = log['target_type']?.toString() ?? '';
    final createdAt = log['created_at']?.toString() ?? '';
    final timeStr = _formatRelativeTime(createdAt);
    final details = (log['details'] as Map<String, dynamic>?) ?? {};

    IconData icon;
    Color iconColor;
    String actionDesc;

    switch (action.toUpperCase()) {
      case 'REMOVE_FACULTY':
        icon = Icons.person_remove_rounded;
        iconColor = Colors.red;
        final name = details['faculty_name']?.toString() ?? 'faculty member';
        final reason = details['reason']?.toString() ?? '';
        actionDesc = 'You removed faculty $name${reason.isNotEmpty ? " — $reason" : ""}';
        break;
      case 'VERIFY_FACULTY':
      case 'VERIFY_EDUCATOR':
        icon = Icons.verified_rounded;
        iconColor = Colors.green;
        final name = details['educator_name']?.toString() ?? 'faculty member';
        actionDesc = 'You verified educator $name';
        break;
      case 'REVOKE_FACULTY':
      case 'REVOKE_EDUCATOR':
        icon = Icons.block_rounded;
        iconColor = Colors.orange;
        final name = details['educator_name']?.toString() ?? 'faculty member';
        actionDesc = 'You revoked verification for $name';
        break;
      case 'APPROVE_APPLICATION':
        icon = Icons.check_circle_rounded;
        iconColor = Colors.green;
        final name = details['applicant_name']?.toString() ?? 'applicant';
        actionDesc = 'You approved application for $name';
        break;
      case 'REJECT_APPLICATION':
        icon = Icons.cancel_rounded;
        iconColor = Colors.red;
        final name = details['applicant_name']?.toString() ?? 'applicant';
        final reason = details['rejection_reason']?.toString() ?? details['admin_note']?.toString() ?? '';
        actionDesc = 'You rejected application for $name${reason.isNotEmpty ? " — $reason" : ""}';
        break;
      case 'VIEW_DOCUMENT':
        icon = Icons.visibility_rounded;
        iconColor = Colors.blue;
        final doc = details['document_type']?.toString() ?? 'document';
        actionDesc = 'Viewed $doc for $targetType';
        break;
      default:
        icon = Icons.history_rounded;
        iconColor = Colors.grey;
        actionDesc = '$action on $targetType';
    }

    return Card(
      elevation: 0,
      color: Colors.white,
      margin: const EdgeInsets.only(bottom: 8),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(color: Colors.grey.shade200),
      ),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Container(
              padding: const EdgeInsets.all(6),
              decoration: BoxDecoration(
                color: iconColor.withValues(alpha: 0.1),
                borderRadius: BorderRadius.circular(8),
              ),
              child: Icon(icon, color: iconColor, size: 18),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    actionDesc,
                    style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w500, color: Color(0xFF1E293B)),
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                  ),
                  const SizedBox(height: 2),
                  Text(
                    timeStr,
                    style: TextStyle(fontSize: 11, color: Colors.grey.shade500),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

// ============================================================
// USER DETAIL & MODERATION BOTTOM SHEET
// ============================================================

class _UserDetailSheet extends StatefulWidget {
  final String userId;
  final VoidCallback onActionCompleted;

  const _UserDetailSheet({
    required this.userId,
    required this.onActionCompleted,
  });

  @override
  State<_UserDetailSheet> createState() => _UserDetailSheetState();
}

class _UserDetailSheetState extends State<_UserDetailSheet> {
  bool _isLoading = true;
  String? _error;
  Map<String, dynamic>? _data;

  @override
  void initState() {
    super.initState();
    _loadUserDetail();
  }

  Future<void> _loadUserDetail() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final token = await TokenStorage.getAccessToken();
      final res = await ApiClient.getAdminUserDetail(
        userId: widget.userId,
        accessToken: token,
      );
      if (mounted) {
        setState(() {
          _data = res;
          _isLoading = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = e.toString().replaceAll('Exception: ', '').trim();
          _isLoading = false;
        });
      }
    }
  }

  Future<void> _showSuspendDialog() async {
    final reasonController = TextEditingController();
    int days = 7;
    final parentCtx = context;

    await showDialog(
      context: context,
      builder: (dlgCtx) => StatefulBuilder(
        builder: (dialogCtx, setDlgState) {
          return AlertDialog(
            title: const Text('Suspend User Account'),
            content: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('Duration *', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13)),
                  const SizedBox(height: 6),
                  DropdownButtonFormField<int>(
                    initialValue: days,
                    decoration: const InputDecoration(border: OutlineInputBorder(), isDense: true),
                    items: const [
                      DropdownMenuItem(value: 3, child: Text('3 Days')),
                      DropdownMenuItem(value: 7, child: Text('7 Days (1 Week)')),
                      DropdownMenuItem(value: 14, child: Text('14 Days (2 Weeks)')),
                      DropdownMenuItem(value: 30, child: Text('30 Days (1 Month)')),
                    ],
                    onChanged: (val) {
                      if (val != null) setDlgState(() => days = val);
                    },
                  ),
                  const SizedBox(height: 12),
                  const Text('Reason *', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13)),
                  const SizedBox(height: 6),
                  TextField(
                    controller: reasonController,
                    maxLines: 2,
                    decoration: const InputDecoration(
                      hintText: 'Reason for suspension (violation details)...',
                      border: OutlineInputBorder(),
                      isDense: true,
                    ),
                  ),
                ],
              ),
            ),
            actions: [
              TextButton(onPressed: () => Navigator.of(dlgCtx).pop(), child: const Text('Cancel')),
              FilledButton(
                style: FilledButton.styleFrom(backgroundColor: Colors.orange.shade800),
                onPressed: () async {
                  final reason = reasonController.text.trim();
                  if (reason.isEmpty) return;
                  final nav = Navigator.of(dlgCtx);
                  final messenger = ScaffoldMessenger.of(parentCtx);
                  try {
                    final token = await TokenStorage.getAccessToken();
                    await ApiClient.suspendUser(
                      userId: widget.userId,
                      reason: reason,
                      days: days,
                      accessToken: token,
                    );
                    nav.pop();
                    messenger.showSnackBar(
                      SnackBar(content: Text('User suspended for $days days.'), backgroundColor: Colors.orange.shade800),
                    );
                    widget.onActionCompleted();
                    _loadUserDetail();
                  } catch (e) {
                    messenger.showSnackBar(
                      SnackBar(content: Text(e.toString().replaceAll('Exception: ', '')), backgroundColor: Colors.red),
                    );
                  }
                },
                child: const Text('Suspend'),
              ),
            ],
          );
        },
      ),
    );
  }

  Future<void> _showBanDialog() async {
    final reasonController = TextEditingController();
    final parentCtx = context;

    await showDialog(
      context: context,
      builder: (dlgCtx) => AlertDialog(
        title: const Text('Ban User Permanently'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Banning will permanently prevent this user from logging in or accessing any AlgoVerse services.',
              style: TextStyle(color: Colors.red, fontSize: 13),
            ),
            const SizedBox(height: 12),
            const Text('Reason for Ban *', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13)),
            const SizedBox(height: 6),
            TextField(
              controller: reasonController,
              maxLines: 2,
              decoration: const InputDecoration(
                hintText: 'Detailed reason for permanent ban...',
                border: OutlineInputBorder(),
                isDense: true,
              ),
            ),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.of(dlgCtx).pop(), child: const Text('Cancel')),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: Colors.red.shade700),
            onPressed: () async {
              final reason = reasonController.text.trim();
              if (reason.isEmpty) return;
              final nav = Navigator.of(dlgCtx);
              final messenger = ScaffoldMessenger.of(parentCtx);
              try {
                final token = await TokenStorage.getAccessToken();
                await ApiClient.banUser(
                  userId: widget.userId,
                  reason: reason,
                  accessToken: token,
                );
                nav.pop();
                messenger.showSnackBar(
                  const SnackBar(content: Text('User account permanently banned.'), backgroundColor: Colors.red),
                );
                widget.onActionCompleted();
                _loadUserDetail();
              } catch (e) {
                messenger.showSnackBar(
                  SnackBar(content: Text(e.toString().replaceAll('Exception: ', '')), backgroundColor: Colors.red),
                );
              }
            },
            child: const Text('Ban Account'),
          ),
        ],
      ),
    );
  }

  Future<void> _showReactivateDialog() async {
    final reasonController = TextEditingController();
    final parentCtx = context;

    await showDialog(
      context: context,
      builder: (dlgCtx) => AlertDialog(
        title: const Text('Reactivate User Account'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'This will lift the suspension/ban and restore full account access.',
              style: TextStyle(fontSize: 13),
            ),
            const SizedBox(height: 12),
            const Text('Reason for Reactivation', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13)),
            const SizedBox(height: 6),
            TextField(
              controller: reasonController,
              maxLines: 2,
              decoration: const InputDecoration(
                hintText: 'e.g. Appeal granted, error resolved...',
                border: OutlineInputBorder(),
                isDense: true,
              ),
            ),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.of(dlgCtx).pop(), child: const Text('Cancel')),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: const Color(0xFF10B981)),
            onPressed: () async {
              final reason = reasonController.text.trim();
              final nav = Navigator.of(dlgCtx);
              final messenger = ScaffoldMessenger.of(parentCtx);
              try {
                final token = await TokenStorage.getAccessToken();
                await ApiClient.reactivateUser(
                  userId: widget.userId,
                  reason: reason.isNotEmpty ? reason : null,
                  accessToken: token,
                );
                nav.pop();
                messenger.showSnackBar(
                  const SnackBar(content: Text('User account reactivated successfully.'), backgroundColor: Color(0xFF10B981)),
                );
                widget.onActionCompleted();
                _loadUserDetail();
              } catch (e) {
                messenger.showSnackBar(
                  SnackBar(content: Text(e.toString().replaceAll('Exception: ', '')), backgroundColor: Colors.red),
                );
              }
            },
            child: const Text('Reactivate'),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    if (_isLoading) {
      return const SizedBox(
        height: 300,
        child: Center(child: CircularProgressIndicator()),
      );
    }

    if (_error != null || _data == null) {
      return Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.error_outline_rounded, size: 48, color: Colors.red.shade400),
            const SizedBox(height: 12),
            Text(_error ?? 'Failed to load user', textAlign: TextAlign.center, style: TextStyle(color: Colors.red.shade700)),
            const SizedBox(height: 16),
            ElevatedButton(onPressed: _loadUserDetail, child: const Text('Retry')),
          ],
        ),
      );
    }

    final user = _data!['user'] as Map<String, dynamic>? ?? {};
    final institution = _data!['institution'] as Map<String, dynamic>?;
    final department = _data!['department'] as Map<String, dynamic>?;
    final teacherProfile = _data!['teacher_profile'] as Map<String, dynamic>?;
    final auditLogs = (_data!['audit_logs'] as List<dynamic>?) ?? [];
    final reportsAgainst = _data!['reports_against_count'] ?? 0;
    final reportsMade = _data!['reports_count'] ?? 0;

    final name = user['name']?.toString() ?? user['username']?.toString() ?? 'User';
    final email = user['email']?.toString() ?? '';
    final role = user['role']?.toString() ?? 'STUDENT';
    final status = user['status']?.toString() ?? 'ACTIVE';
    final suspendedUntil = user['suspended_until']?.toString();
    final suspensionReason = user['suspension_reason']?.toString();
    final banReason = user['ban_reason']?.toString();

    Color statusColor = Colors.green;
    if (status == 'SUSPENDED') statusColor = Colors.orange;
    if (status == 'BANNED') statusColor = Colors.red;

    return DraggableScrollableSheet(
      initialChildSize: 0.85,
      minChildSize: 0.5,
      maxChildSize: 0.95,
      expand: false,
      builder: (ctx, scrollCtrl) {
        return SingleChildScrollView(
          controller: scrollCtrl,
          padding: const EdgeInsets.fromLTRB(20, 12, 20, 24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Handle
              Center(
                child: Container(
                  width: 40,
                  height: 4,
                  margin: const EdgeInsets.only(bottom: 16),
                  decoration: BoxDecoration(color: Colors.grey.shade300, borderRadius: BorderRadius.circular(2)),
                ),
              ),

              // User Header
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  CircleAvatar(
                    radius: 28,
                    backgroundColor: Colors.indigo.shade50,
                    child: Text(
                      name.isNotEmpty ? name[0].toUpperCase() : 'U',
                      style: TextStyle(fontSize: 22, fontWeight: FontWeight.bold, color: Colors.indigo.shade800),
                    ),
                  ),
                  const SizedBox(width: 14),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(name, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
                        const SizedBox(height: 2),
                        Text(email, style: TextStyle(fontSize: 13, color: Colors.grey.shade600)),
                        const SizedBox(height: 8),
                        Wrap(
                          spacing: 6,
                          runSpacing: 4,
                          children: [
                            Container(
                              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                              decoration: BoxDecoration(color: Colors.indigo.shade50, borderRadius: BorderRadius.circular(6)),
                              child: Text(role, style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: Colors.indigo.shade700)),
                            ),
                            Container(
                              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                              decoration: BoxDecoration(
                                color: statusColor.withValues(alpha: 0.1),
                                borderRadius: BorderRadius.circular(6),
                                border: Border.all(color: statusColor.withValues(alpha: 0.3)),
                              ),
                              child: Text(status, style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: statusColor)),
                            ),
                            if (user['is_verified'] == true)
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                                decoration: BoxDecoration(color: Colors.green.shade50, borderRadius: BorderRadius.circular(6)),
                                child: Text('VERIFIED', style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: Colors.green.shade700)),
                              ),
                          ],
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 16),

              // Suspension or Ban Warning Box
              if (status == 'SUSPENDED')
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(12),
                  margin: const EdgeInsets.only(bottom: 16),
                  decoration: BoxDecoration(
                    color: Colors.orange.shade50,
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(color: Colors.orange.shade200),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Icon(Icons.warning_amber_rounded, size: 18, color: Colors.orange.shade800),
                          const SizedBox(width: 6),
                          Text('Account Suspended', style: TextStyle(fontWeight: FontWeight.bold, color: Colors.orange.shade900)),
                        ],
                      ),
                      if (suspendedUntil != null) ...[
                        const SizedBox(height: 4),
                        Text('Expires: $suspendedUntil', style: TextStyle(fontSize: 12, color: Colors.orange.shade900)),
                      ],
                      if (suspensionReason != null) ...[
                        const SizedBox(height: 2),
                        Text('Reason: $suspensionReason', style: TextStyle(fontSize: 12, color: Colors.orange.shade900)),
                      ],
                    ],
                  ),
                ),

              if (status == 'BANNED')
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(12),
                  margin: const EdgeInsets.only(bottom: 16),
                  decoration: BoxDecoration(
                    color: Colors.red.shade50,
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(color: Colors.red.shade200),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Icon(Icons.block_rounded, size: 18, color: Colors.red.shade800),
                          const SizedBox(width: 6),
                          Text('Account Permanently Banned', style: TextStyle(fontWeight: FontWeight.bold, color: Colors.red.shade900)),
                        ],
                      ),
                      if (banReason != null) ...[
                        const SizedBox(height: 4),
                        Text('Reason: $banReason', style: TextStyle(fontSize: 12, color: Colors.red.shade900)),
                      ],
                    ],
                  ),
                ),

              // Moderation Actions Bar
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: const Color(0xFFF1F5F9),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Moderation Actions', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13)),
                    const SizedBox(height: 10),
                    Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: [
                        if (status == 'ACTIVE') ...[
                          OutlinedButton.icon(
                            icon: const Icon(Icons.timer_outlined, size: 16),
                            label: const Text('Suspend'),
                            style: OutlinedButton.styleFrom(foregroundColor: Colors.orange.shade800),
                            onPressed: _showSuspendDialog,
                          ),
                          FilledButton.icon(
                            icon: const Icon(Icons.block, size: 16),
                            label: const Text('Ban Account'),
                            style: FilledButton.styleFrom(backgroundColor: Colors.red.shade700),
                            onPressed: _showBanDialog,
                          ),
                        ] else ...[
                          FilledButton.icon(
                            icon: const Icon(Icons.lock_open_rounded, size: 16),
                            label: const Text('Reactivate Account'),
                            style: FilledButton.styleFrom(backgroundColor: const Color(0xFF10B981)),
                            onPressed: _showReactivateDialog,
                          ),
                          if (status == 'SUSPENDED')
                            OutlinedButton.icon(
                              icon: const Icon(Icons.block, size: 16),
                              label: const Text('Ban Permanently'),
                              style: OutlinedButton.styleFrom(foregroundColor: Colors.red.shade700),
                              onPressed: _showBanDialog,
                            ),
                        ],
                      ],
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),

              // Network Affiliation
              const Text('Network Affiliation', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14)),
              const SizedBox(height: 8),
              Card(
                elevation: 0,
                color: Colors.white,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10), side: BorderSide(color: Colors.grey.shade200)),
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Column(
                    children: [
                      Row(
                        children: [
                          const Icon(Icons.account_balance_rounded, size: 16, color: Colors.indigo),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              institution != null ? institution['name']?.toString() ?? 'Unknown' : 'No Institution Attached',
                              style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13),
                            ),
                          ),
                        ],
                      ),
                      if (department != null) ...[
                        const Divider(height: 16),
                        Row(
                          children: [
                            const Icon(Icons.business_rounded, size: 16, color: Colors.purple),
                            const SizedBox(width: 8),
                            Expanded(
                              child: Text(
                                department['name']?.toString() ?? '',
                                style: const TextStyle(fontSize: 12),
                              ),
                            ),
                          ],
                        ),
                      ],
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 16),

              // Reports Overview
              const Text('Trust & Safety Reports', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14)),
              const SizedBox(height: 8),
              Row(
                children: [
                  Expanded(
                    child: Container(
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: Colors.red.shade50,
                        borderRadius: BorderRadius.circular(10),
                        border: Border.all(color: Colors.red.shade100),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('Reports Against', style: TextStyle(fontSize: 11, color: Colors.red.shade700, fontWeight: FontWeight.bold)),
                          const SizedBox(height: 4),
                          Text('$reportsAgainst', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold, color: Colors.red.shade900)),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Container(
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: Colors.blue.shade50,
                        borderRadius: BorderRadius.circular(10),
                        border: Border.all(color: Colors.blue.shade100),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('Reports Submitted', style: TextStyle(fontSize: 11, color: Colors.blue.shade700, fontWeight: FontWeight.bold)),
                          const SizedBox(height: 4),
                          Text('$reportsMade', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold, color: Colors.blue.shade900)),
                        ],
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 16),

              // Faculty Details Link if applicable
              if (teacherProfile != null) ...[
                const Text('Faculty Profile', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14)),
                const SizedBox(height: 8),
                Card(
                  elevation: 0,
                  color: Colors.white,
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10), side: BorderSide(color: Colors.grey.shade200)),
                  child: Padding(
                    padding: const EdgeInsets.all(12),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Designation: ${teacherProfile['designation'] ?? teacherProfile['title'] ?? 'Educator'}',
                          style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13),
                        ),
                        if (teacherProfile['bio'] != null && (teacherProfile['bio'] as String).isNotEmpty) ...[
                          const SizedBox(height: 4),
                          Text(teacherProfile['bio'], style: TextStyle(fontSize: 12, color: Colors.grey.shade700)),
                        ],
                        const SizedBox(height: 10),
                        OutlinedButton.icon(
                          icon: const Icon(Icons.manage_accounts_rounded, size: 16),
                          label: const Text('Open Faculty Details & Mentorship'),
                          onPressed: () {
                            Navigator.of(ctx).pop();
                            Navigator.of(context).push(
                              MaterialPageRoute(
                                builder: (_) => FacultyDetailPage(teacherId: widget.userId, initialName: name),
                              ),
                            );
                          },
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 16),
              ],

              // Audit Logs
              if (auditLogs.isNotEmpty) ...[
                const Text('Recent Audit Logs', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14)),
                const SizedBox(height: 8),
                ...auditLogs.take(5).map((log) {
                  final action = log['action']?.toString() ?? 'ACTION';
                  final details = log['details'] as Map<String, dynamic>? ?? {};
                  final reason = details['reason']?.toString() ?? '';
                  final createdAt = log['created_at']?.toString() ?? '';
                  return Container(
                    margin: const EdgeInsets.only(bottom: 6),
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: const Color(0xFFF8FAFC),
                      borderRadius: BorderRadius.circular(8),
                      border: Border.all(color: Colors.grey.shade200),
                    ),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Icon(Icons.history_rounded, size: 16, color: Colors.grey),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(action, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 12)),
                              if (reason.isNotEmpty)
                                Text('Reason: $reason', style: TextStyle(fontSize: 11, color: Colors.grey.shade700)),
                              Text(createdAt, style: TextStyle(fontSize: 10, color: Colors.grey.shade500)),
                            ],
                          ),
                        ),
                      ],
                    ),
                  );
                }),
              ],
            ],
          ),
        );
      },
    );
  }
}
