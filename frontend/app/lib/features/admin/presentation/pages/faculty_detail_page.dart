import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../../core/network/api_client.dart';
import '../../../../core/storage/token_storage.dart';

class FacultyDetailPage extends ConsumerStatefulWidget {
  final String teacherId;
  final String? initialName;

  const FacultyDetailPage({
    super.key,
    required this.teacherId,
    this.initialName,
  });

  @override
  ConsumerState<FacultyDetailPage> createState() => _FacultyDetailPageState();
}

class _FacultyDetailPageState extends ConsumerState<FacultyDetailPage> {
  bool _isLoading = true;
  String? _error;
  Map<String, dynamic>? _faculty;
  bool _isActionProcessing = false;

  @override
  void initState() {
    super.initState();
    _loadFacultyDetail();
  }

  Future<void> _loadFacultyDetail() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final token = await TokenStorage.getAccessToken();
      final data = await ApiClient.getAdminEducatorDetail(
        teacherId: widget.teacherId,
        accessToken: token,
      );
      if (mounted) {
        setState(() {
          _faculty = data;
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

  Future<void> _viewDocument(Map<String, dynamic> doc) async {
    final docId = doc['id']?.toString();
    if (docId == null) return;

    if (doc['is_deleted'] == true || doc['is_purged'] == true) {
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
      final res = await ApiClient.getAdminFacultyDocumentSignedUrl(
        teacherId: widget.teacherId,
        documentId: docId,
        accessToken: token,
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
          content: Text(e.toString().replaceAll('Exception: ', '').trim()),
          backgroundColor: Colors.red.shade700,
        ),
      );
    }
  }

  Future<void> _handleVerifyOrRevoke(bool verify) async {
    setState(() => _isActionProcessing = true);
    try {
      final token = await TokenStorage.getAccessToken();
      if (verify) {
        await ApiClient.verifyEducator(educatorId: widget.teacherId, accessToken: token);
      } else {
        await ApiClient.revokeEducator(educatorId: widget.teacherId, accessToken: token);
      }
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(verify ? 'Faculty verified successfully!' : 'Faculty verification revoked.'),
          backgroundColor: verify ? const Color(0xFF10B981) : Colors.orange.shade800,
        ),
      );
      _loadFacultyDetail();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Action failed: ${e.toString().replaceAll('Exception: ', '')}'),
          backgroundColor: Colors.red.shade700,
        ),
      );
    } finally {
      if (mounted) setState(() => _isActionProcessing = false);
    }
  }

  Future<void> _showRemoveFacultyDialog() async {
    final reasonController = TextEditingController();
    final confirmController = TextEditingController();
    final formKey = GlobalKey<FormState>();

    final confirmed = await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (ctx) {
        return StatefulBuilder(
          builder: (dialogCtx, setDialogState) {
            final isConfirmValid = confirmController.text.trim() == 'REMOVE';
            final isReasonValid = reasonController.text.trim().length >= 5 &&
                reasonController.text.trim().length <= 300;
            final canSubmit = isConfirmValid && isReasonValid;

            return AlertDialog(
              title: const Row(
                children: [
                  Icon(Icons.warning_amber_rounded, color: Colors.red),
                  SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      'Remove Faculty Member',
                      style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
                    ),
                  ),
                ],
              ),
              content: SingleChildScrollView(
                child: Form(
                  key: formKey,
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Container(
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(
                          color: Colors.red.shade50,
                          borderRadius: BorderRadius.circular(8),
                          border: Border.all(color: Colors.red.shade200),
                        ),
                        child: const Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'This action will execute the following:',
                              style: TextStyle(
                                fontWeight: FontWeight.bold,
                                fontSize: 13,
                                color: Colors.red,
                              ),
                            ),
                            SizedBox(height: 6),
                            Text('• Revert role to Student (account & history kept)', style: TextStyle(fontSize: 12)),
                            Text('• Deactivate classroom code', style: TextStyle(fontSize: 12)),
                            Text('• End mentorships & reject pending requests', style: TextStyle(fontSize: 12)),
                            Text('• Unpublish custom problems & quizzes', style: TextStyle(fontSize: 12)),
                            Text('• Send notification to teacher and students', style: TextStyle(fontSize: 12)),
                            Text('• Record admin audit log entry', style: TextStyle(fontSize: 12)),
                          ],
                        ),
                      ),
                      const SizedBox(height: 16),
                      const Text(
                        'Reason for removal (required, 5-300 chars):',
                        style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
                      ),
                      const SizedBox(height: 6),
                      TextFormField(
                        controller: reasonController,
                        maxLines: 3,
                        maxLength: 300,
                        decoration: InputDecoration(
                          hintText: 'e.g. Terms violation, requested departure, inactive account...',
                          hintStyle: TextStyle(fontSize: 12, color: Colors.grey.shade400),
                          border: const OutlineInputBorder(),
                        ),
                        onChanged: (_) => setDialogState(() {}),
                      ),
                      const SizedBox(height: 12),
                      const Text(
                        'Type REMOVE to confirm:',
                        style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
                      ),
                      const SizedBox(height: 6),
                      TextFormField(
                        controller: confirmController,
                        decoration: const InputDecoration(
                          hintText: 'REMOVE',
                          border: OutlineInputBorder(),
                        ),
                        onChanged: (_) => setDialogState(() {}),
                      ),
                    ],
                  ),
                ),
              ),
              actions: [
                TextButton(
                  onPressed: () => Navigator.of(ctx).pop(false),
                  child: const Text('Cancel'),
                ),
                FilledButton(
                  style: FilledButton.styleFrom(backgroundColor: Colors.red),
                  onPressed: canSubmit
                      ? () => Navigator.of(ctx).pop(true)
                      : null,
                  child: const Text('Remove Faculty'),
                ),
              ],
            );
          },
        );
      },
    );

    if (confirmed != true) return;

    setState(() => _isActionProcessing = true);
    try {
      final token = await TokenStorage.getAccessToken();
      await ApiClient.removeAdminFaculty(
        teacherId: widget.teacherId,
        reason: reasonController.text.trim(),
        accessToken: token,
      );

      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Faculty member successfully removed. Role reverted to student.'),
          backgroundColor: Colors.orange,
        ),
      );
      Navigator.of(context).pop(true); // Return to faculty list with refresh flag
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Removal failed: ${e.toString().replaceAll('Exception: ', '')}'),
          backgroundColor: Colors.red.shade700,
        ),
      );
    } finally {
      if (mounted) setState(() => _isActionProcessing = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFFF8FAFC),
      appBar: AppBar(
        titleSpacing: 0,
        title: Text(
          widget.initialName ?? 'Faculty Profile',
          style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 18),
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
        ),
        backgroundColor: Colors.white,
        elevation: 0,
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh_rounded),
            onPressed: _loadFacultyDetail,
            tooltip: 'Refresh Profile',
          ),
        ],
      ),
      body: _buildBody(),
    );
  }

  Widget _buildBody() {
    if (_isLoading) {
      return const Center(child: CircularProgressIndicator());
    }

    if (_error != null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(Icons.error_outline_rounded, size: 48, color: Colors.red.shade400),
              const SizedBox(height: 12),
              Text(_error!, textAlign: TextAlign.center, style: TextStyle(color: Colors.red.shade700)),
              const SizedBox(height: 16),
              ElevatedButton(onPressed: _loadFacultyDetail, child: const Text('Retry')),
            ],
          ),
        ),
      );
    }

    final data = _faculty ?? {};
    final name = data['name']?.toString() ?? 'Faculty Member';
    final email = data['email']?.toString() ?? '';
    final role = data['role']?.toString() ?? 'ASSISTANT';
    final status = data['status']?.toString() ?? (data['is_verified'] == true ? 'VERIFIED' : 'PENDING');
    final isVerified = data['is_verified'] as bool? ?? false;
    final isRemoved = status.toUpperCase() == 'REMOVED';
    final institution = data['institution']?.toString() ?? 'Unknown Institution';
    final designation = data['designation']?.toString() ?? 'Educator';
    final subject = data['subject_expertise']?.toString() ?? '';
    final bio = data['bio']?.toString() ?? '';
    final dob = data['date_of_birth']?.toString() ?? '';
    final age = data['age']?.toString() ?? '';
    final approvedAt = data['approved_at']?.toString() ?? '';
    final approvedBy = data['approved_by_admin_name']?.toString() ?? '';
    final classCode = data['class_code']?.toString() ?? 'N/A';
    final isClassActive = data['is_class_active'] as bool? ?? true;
    final capacity = data['capacity']?.toString() ?? '30';
    final mentees = data['approved_mentees_count'] ?? data['approved_mentees'] ?? 0;
    final problems = data['published_problems_count'] ?? 0;
    final quizzes = data['published_quizzes_count'] ?? 0;
    final avgRating = data['average_rating']?.toString() ?? 'N/A';
    final documents = (data['documents'] as List<dynamic>?) ?? [];
    final appHistory = (data['application_history'] as List<dynamic>?) ?? [];

    final isProfessor = role.toUpperCase() == 'PROFESSOR';

    return RefreshIndicator(
      onRefresh: _loadFacultyDetail,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          // 1. Header Card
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
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      CircleAvatar(
                        radius: 28,
                        backgroundColor: isVerified
                            ? Colors.green.shade100
                            : isRemoved
                                ? Colors.red.shade100
                                : Colors.amber.shade100,
                        child: Text(
                          name.isNotEmpty ? name[0].toUpperCase() : 'F',
                          style: TextStyle(
                            fontSize: 22,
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
                            Text(
                              name,
                              style: const TextStyle(
                                fontSize: 18,
                                fontWeight: FontWeight.bold,
                                color: Color(0xFF0F172A),
                              ),
                              maxLines: 2,
                              overflow: TextOverflow.ellipsis,
                            ),
                            const SizedBox(height: 2),
                            Text(
                              email,
                              style: TextStyle(fontSize: 13, color: Colors.grey.shade700),
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                            ),
                            const SizedBox(height: 8),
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
                                      fontSize: 11,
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
                                      fontSize: 11,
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
                          ],
                        ),
                      ),
                    ],
                  ),
                  const Divider(height: 24),
                  _buildDetailRow(Icons.school_outlined, 'Institution', institution),
                  const SizedBox(height: 6),
                  _buildDetailRow(Icons.badge_outlined, 'Designation', designation),
                  if (subject.isNotEmpty) ...[
                    const SizedBox(height: 6),
                    _buildDetailRow(Icons.menu_book_outlined, 'Expertise', subject),
                  ],
                  if (dob.isNotEmpty || age.isNotEmpty) ...[
                    const SizedBox(height: 6),
                    _buildDetailRow(
                      Icons.cake_outlined,
                      'Date of Birth',
                      '$dob ${age.isNotEmpty ? "($age yrs)" : ""}',
                    ),
                  ],
                  if (approvedAt.isNotEmpty) ...[
                    const SizedBox(height: 6),
                    _buildDetailRow(
                      Icons.verified_outlined,
                      'Approved',
                      '${approvedAt.split('T').first} ${approvedBy.isNotEmpty ? "by $approvedBy" : ""}',
                    ),
                  ],
                  if (bio.isNotEmpty) ...[
                    const SizedBox(height: 10),
                    Text(
                      bio,
                      style: TextStyle(fontSize: 13, color: Colors.grey.shade700, fontStyle: FontStyle.italic),
                    ),
                  ],
                ],
              ),
            ),
          ),
          const SizedBox(height: 14),

          // 2. Stats Row
          Row(
            children: [
              Expanded(
                child: _buildStatCard('Mentees', '$mentees', Icons.people_alt_outlined, Colors.blue),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: _buildStatCard('Problems', '$problems', Icons.code_rounded, Colors.purple),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: _buildStatCard('Quizzes', '$quizzes', Icons.quiz_outlined, Colors.amber),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: _buildStatCard('Rating', avgRating != 'N/A' ? '$avgRating ★' : 'N/A', Icons.star_outline_rounded, Colors.teal),
              ),
            ],
          ),
          const SizedBox(height: 14),

          // 3. Classroom Card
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
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Classroom Details',
                    style: TextStyle(fontSize: 15, fontWeight: FontWeight.bold, color: Color(0xFF0F172A)),
                  ),
                  const SizedBox(height: 12),
                  Row(
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text('Class Code', style: TextStyle(fontSize: 12, color: Colors.grey.shade600)),
                            const SizedBox(height: 2),
                            Text(
                              classCode,
                              style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold, letterSpacing: 1),
                            ),
                          ],
                        ),
                      ),
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                        decoration: BoxDecoration(
                          color: isClassActive ? Colors.green.shade50 : Colors.red.shade50,
                          borderRadius: BorderRadius.circular(8),
                          border: Border.all(
                            color: isClassActive ? Colors.green.shade300 : Colors.red.shade300,
                          ),
                        ),
                        child: Text(
                          isClassActive ? 'ACTIVE' : 'INACTIVE',
                          style: TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.bold,
                            color: isClassActive ? Colors.green.shade800 : Colors.red.shade800,
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  Text(
                    'Mentee Capacity: $mentees / $capacity enrolled',
                    style: TextStyle(fontSize: 13, color: Colors.grey.shade700),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 14),

          // 4. Verification Documents Card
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
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Verification Documents',
                    style: TextStyle(fontSize: 15, fontWeight: FontWeight.bold, color: Color(0xFF0F172A)),
                  ),
                  const SizedBox(height: 12),
                  if (documents.isEmpty)
                    Text(
                      'No documents uploaded for this faculty account.',
                      style: TextStyle(fontSize: 13, color: Colors.grey.shade500),
                    )
                  else
                    ...documents.map((docItem) {
                      final docMap = docItem as Map<String, dynamic>;
                      final filename = docMap['original_filename']?.toString() ?? 'Document';
                      final docType = _formatDocType(docMap['document_type']?.toString());
                      final sizeStr = _formatDocSize(docMap['size_bytes']);
                      final isPurged = docMap['is_deleted'] == true ||
                          docMap['deleted_at'] != null ||
                          docMap['is_purged'] == true;

                      return Container(
                        margin: const EdgeInsets.only(bottom: 8),
                        padding: const EdgeInsets.all(10),
                        decoration: BoxDecoration(
                          color: isPurged ? Colors.grey.shade50 : const Color(0xFFF8FAFC),
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(
                            color: isPurged ? Colors.grey.shade300 : Colors.indigo.shade100,
                          ),
                        ),
                        child: Row(
                          children: [
                            Icon(
                              filename.toLowerCase().endsWith('.pdf')
                                  ? Icons.picture_as_pdf_rounded
                                  : Icons.image_rounded,
                              size: 22,
                              color: isPurged ? Colors.grey : Colors.indigo,
                            ),
                            const SizedBox(width: 10),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    '$docType • $filename',
                                    style: TextStyle(
                                      fontSize: 12,
                                      fontWeight: FontWeight.w600,
                                      color: isPurged ? Colors.grey.shade600 : const Color(0xFF1E293B),
                                    ),
                                    maxLines: 1,
                                    overflow: TextOverflow.ellipsis,
                                  ),
                                  Text(
                                    isPurged
                                        ? 'Deleted after review (30-day retention)'
                                        : sizeStr,
                                    style: TextStyle(
                                      fontSize: 11,
                                      color: isPurged ? Colors.orange.shade800 : Colors.grey.shade600,
                                      fontStyle: isPurged ? FontStyle.italic : FontStyle.normal,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                            if (!isPurged)
                              TextButton.icon(
                                onPressed: () => _viewDocument(docMap),
                                style: TextButton.styleFrom(
                                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                                  minimumSize: Size.zero,
                                  tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                                ),
                                icon: const Icon(Icons.visibility_outlined, size: 14),
                                label: const Text('View', style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold)),
                              ),
                          ],
                        ),
                      );
                    }),
                ],
              ),
            ),
          ),
          const SizedBox(height: 14),

          // 5. Application History Timeline
          if (appHistory.isNotEmpty) ...[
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
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Application History',
                      style: TextStyle(fontSize: 15, fontWeight: FontWeight.bold, color: Color(0xFF0F172A)),
                    ),
                    const SizedBox(height: 12),
                    ...appHistory.map((hItem) {
                      final h = hItem as Map<String, dynamic>;
                      final hStatus = h['status']?.toString() ?? 'PENDING';
                      final hRole = h['requested_role']?.toString() ?? 'EDUCATOR';
                      final hDate = h['created_at']?.toString() ?? '';
                      final hNote = h['admin_note']?.toString() ?? '';

                      return Padding(
                        padding: const EdgeInsets.only(bottom: 10),
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Icon(
                              hStatus == 'APPROVED'
                                  ? Icons.check_circle_rounded
                                  : hStatus == 'REJECTED'
                                      ? Icons.cancel_rounded
                                      : Icons.pending_rounded,
                              size: 18,
                              color: hStatus == 'APPROVED'
                                  ? Colors.green
                                  : hStatus == 'REJECTED'
                                      ? Colors.red
                                      : Colors.amber.shade800,
                            ),
                            const SizedBox(width: 8),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Row(
                                    children: [
                                      Expanded(
                                        child: Text(
                                          '$hStatus ($hRole)',
                                          style: const TextStyle(fontSize: 12, fontWeight: FontWeight.bold),
                                          maxLines: 1,
                                          overflow: TextOverflow.ellipsis,
                                        ),
                                      ),
                                      const SizedBox(width: 8),
                                      Text(
                                        hDate.length >= 10 ? hDate.substring(0, 10) : hDate,
                                        style: TextStyle(fontSize: 11, color: Colors.grey.shade500),
                                      ),
                                    ],
                                  ),
                                  if (hNote.isNotEmpty) ...[
                                    const SizedBox(height: 2),
                                    Text(
                                      'Note: $hNote',
                                      style: TextStyle(fontSize: 11, color: Colors.grey.shade700, fontStyle: FontStyle.italic),
                                    ),
                                  ],
                                ],
                              ),
                            ),
                          ],
                        ),
                      );
                    }),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 14),
          ],

          // 6. Action Buttons
          if (_isActionProcessing)
            const Center(
              child: Padding(
                padding: EdgeInsets.all(16),
                child: CircularProgressIndicator(),
              ),
            )
          else ...[
            Wrap(
              spacing: 12,
              runSpacing: 10,
              alignment: WrapAlignment.end,
              children: [
                if (!isVerified && !isRemoved)
                  FilledButton.icon(
                    onPressed: () => _handleVerifyOrRevoke(true),
                    style: FilledButton.styleFrom(
                      backgroundColor: const Color(0xFF10B981),
                      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                    ),
                    icon: const Icon(Icons.check_rounded, size: 16),
                    label: const Text('Verify Educator', style: TextStyle(fontWeight: FontWeight.bold)),
                  ),
                if (isVerified && !isRemoved)
                  OutlinedButton.icon(
                    onPressed: () => _handleVerifyOrRevoke(false),
                    style: OutlinedButton.styleFrom(
                      foregroundColor: Colors.orange.shade800,
                      side: BorderSide(color: Colors.orange.shade400),
                      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                    ),
                    icon: const Icon(Icons.block_rounded, size: 16),
                    label: const Text('Revoke Verification'),
                  ),
                if (!isRemoved)
                  FilledButton.icon(
                    onPressed: _showRemoveFacultyDialog,
                    style: FilledButton.styleFrom(
                      backgroundColor: Colors.red.shade700,
                      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                    ),
                    icon: const Icon(Icons.person_remove_rounded, size: 16),
                    label: const Text('Remove from Faculty', style: TextStyle(fontWeight: FontWeight.bold)),
                  ),
              ],
            ),
          ],
          const SizedBox(height: 24),
        ],
      ),
    );
  }

  Widget _buildDetailRow(IconData icon, String label, String value) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(icon, size: 15, color: Colors.grey.shade500),
        const SizedBox(width: 6),
        Text('$label: ', style: TextStyle(fontSize: 12, color: Colors.grey.shade600, fontWeight: FontWeight.w500)),
        Expanded(
          child: Text(
            value,
            style: const TextStyle(fontSize: 12, color: Color(0xFF1E293B), fontWeight: FontWeight.w600),
            maxLines: 2,
            overflow: TextOverflow.ellipsis,
          ),
        ),
      ],
    );
  }

  Widget _buildStatCard(String label, String value, IconData icon, Color color) {
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 8),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: Colors.grey.shade200),
      ),
      child: Column(
        children: [
          Icon(icon, size: 20, color: color),
          const SizedBox(height: 4),
          FittedBox(
            fit: BoxFit.scaleDown,
            child: Text(
              value,
              style: const TextStyle(fontSize: 15, fontWeight: FontWeight.bold, color: Color(0xFF0F172A)),
            ),
          ),
          const SizedBox(height: 2),
          Text(
            label,
            style: TextStyle(fontSize: 11, color: Colors.grey.shade600),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
          ),
        ],
      ),
    );
  }
}
