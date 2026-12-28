import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../../../core/constants/app_routes.dart';
import '../../../../core/constants/dob_constants.dart';
import '../../../../core/network/api_client.dart';
import '../../../../core/storage/token_storage.dart';

class BecomeEducatorPage extends StatefulWidget {
  const BecomeEducatorPage({super.key});

  @override
  State<BecomeEducatorPage> createState() => _BecomeEducatorPageState();
}

class _BecomeEducatorPageState extends State<BecomeEducatorPage> {
  final _formKey = GlobalKey<FormState>();

  final _institutionController = TextEditingController();
  final _subjectController = TextEditingController();
  final _bioController = TextEditingController();
  final _supervisorEmailController = TextEditingController();

  DateTime? _selectedDob;
  String _selectedDesignation = 'Professor';

  bool _isSubmitting = false;
  bool _isLoadingUser = true;
  bool _hasProfileDob = false;
  bool _isDobLocked = false;
  Map<String, dynamic>? _userData;

  String _selectedDocType = 'FACULTY_ID_CARD';
  final List<PlatformFile> _selectedFiles = [];
  bool _consentAgreed = false;
  String? _fileError;
  bool _isPickingFile = false;

  Map<String, dynamic>? _existingApplication;
  Map<String, dynamic>? _userInstitution;
  bool _hasVerifiedCollegeEmail = false;
  String? _selectedInstitutionId;
  String? _selectedDepartmentId;
  final _provideInfoController = TextEditingController();
  bool _isSubmittingInfo = false;

  final Map<String, String> _documentTypeLabels = {
    'FACULTY_ID_CARD': 'Faculty ID Card (Recommended)',
    'INSTITUTION_LETTER': 'Institution Letter / Appointment',
    'MASKED_AADHAAR': 'Masked Aadhaar (Only last 4 digits visible)',
    'OTHER_GOVT_ID': 'Other Government ID',
    'PAN': 'PAN Card',
    'PASSPORT': 'Passport',
  };

  final List<String> _allDesignations = [
    'Professor',
    'Assistant Professor',
    'Industry Educator',
    'Teaching Assistant',
  ];

  @override
  void initState() {
    super.initState();
    _loadUserProfile();
  }

  Future<void> _loadUserProfile() async {
    setState(() => _isLoadingUser = true);
    try {
      final token = await TokenStorage.getAccessToken();
      if (token != null && token.isNotEmpty) {
        final user = await ApiClient.me(token);
        _userData = user;
        final dobStr = user['date_of_birth']?.toString();
        if (dobStr != null && dobStr.isNotEmpty) {
          _selectedDob = DateTime.tryParse(dobStr);
          _hasProfileDob = true;
        }
        _isDobLocked = user['is_dob_locked'] == true;
        if (_isUnder25) {
          _selectedDesignation = 'Teaching Assistant';
        }

        try {
          final app = await ApiClient.getMyEducatorApplication(accessToken: token);
          _existingApplication = app;
        } catch (_) {}

        try {
          final inst = await ApiClient.getUserInstitution(accessToken: token);
          _userInstitution = inst;
          if (inst != null) {
            final ver = inst['verification']?.toString();
            _hasVerifiedCollegeEmail = (ver == 'EMAIL_VERIFIED' || ver == 'ADMIN_VERIFIED');
            _selectedInstitutionId = inst['institution']?['id']?.toString() ?? inst['institution_id']?.toString();
            _selectedDepartmentId = inst['department_id']?.toString();
            final name = inst['institution']?['name']?.toString() ?? '';
            if (name.isNotEmpty && _institutionController.text.isEmpty) {
              _institutionController.text = name;
            }
          }
        } catch (_) {}
      }
    } catch (_) {}
    if (mounted) {
      setState(() => _isLoadingUser = false);
    }
  }

  @override
  void dispose() {
    _institutionController.dispose();
    _subjectController.dispose();
    _bioController.dispose();
    _supervisorEmailController.dispose();
    _provideInfoController.dispose();
    super.dispose();
  }

  int? get _computedAge {
    return DobConstants.computeAge(_selectedDob);
  }

  bool get _isUnder25 {
    final age = _computedAge;
    return age != null && age <= 25;
  }

  bool get _requiresSupervisor {
    return _isUnder25 || _selectedDesignation == 'Teaching Assistant';
  }

  Future<void> _pickDateOfBirth() async {
    final initialDate = DobConstants.initialPickerDate(_selectedDob);
    final picked = await showDatePicker(
      context: context,
      initialDate: initialDate,
      firstDate: DobConstants.minBirthDate,
      lastDate: DobConstants.maxBirthDate,
      helpText: 'Select Date of Birth',
    );

    if (picked != null) {
      setState(() {
        _selectedDob = picked;
        if (_isUnder25) {
          _selectedDesignation = 'Teaching Assistant';
        }
      });
    }
  }

  Future<void> _pickDocumentFile() async {
    if (_selectedFiles.length >= 2) {
      setState(() => _fileError = 'Maximum of 2 documents allowed (e.g. front + back).');
      return;
    }

    setState(() {
      _isPickingFile = true;
      _fileError = null;
    });

    try {
      final result = await FilePicker.platform.pickFiles(
        type: FileType.custom,
        allowedExtensions: ['jpg', 'jpeg', 'png', 'pdf'],
        withData: true,
      );

      if (result != null && result.files.isNotEmpty) {
        final file = result.files.first;
        final ext = file.extension?.toLowerCase();
        if (ext != 'jpg' && ext != 'jpeg' && ext != 'png' && ext != 'pdf') {
          setState(() => _fileError = 'Only JPEG, PNG, and PDF files are allowed.');
          return;
        }

        if (file.size > 5 * 1024 * 1024) {
          setState(() => _fileError = 'File exceeds maximum size of 5 MB.');
          return;
        }

        if (file.bytes == null || file.bytes!.isEmpty) {
          setState(() => _fileError = 'Could not read file data. Please try another file.');
          return;
        }

        setState(() {
          _selectedFiles.add(file);
          _fileError = null;
        });
      }
    } catch (e) {
      setState(() => _fileError = 'Failed to select file: $e');
    } finally {
      if (mounted) setState(() => _isPickingFile = false);
    }
  }

  void _removeDocumentFile(int index) {
    setState(() {
      if (index >= 0 && index < _selectedFiles.length) {
        _selectedFiles.removeAt(index);
        _fileError = null;
      }
    });
  }

  String _formatFileSize(int bytes) {
    if (bytes < 1024) return '$bytes B';
    if (bytes < 1024 * 1024) return '${(bytes / 1024).toStringAsFixed(1)} KB';
    return '${(bytes / (1024 * 1024)).toStringAsFixed(2)} MB';
  }

  bool get _canSubmit {
    if (_isSubmitting) return false;
    if (_selectedDob == null) return false;
    if (!DobConstants.isWithinRange(_selectedDob!)) return false;
    if (_isUnder25 && _selectedDesignation == 'Professor') return false;
    if (!_hasVerifiedCollegeEmail && _selectedFiles.isEmpty) return false;
    if (!_consentAgreed) return false;
    return true;
  }

  Future<void> _submit() async {
    if (_selectedDob == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Please select your Date of Birth before submitting.'),
          backgroundColor: Colors.red,
        ),
      );
      return;
    }

    if (!DobConstants.isWithinRange(_selectedDob!)) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Age must be between 17 and 80 years old.'),
          backgroundColor: Colors.red,
        ),
      );
      return;
    }

    if (!_hasVerifiedCollegeEmail && _selectedFiles.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Verification evidence required: verify college email or upload an ID document.'),
          backgroundColor: Colors.red,
        ),
      );
      return;
    }

    if (!_consentAgreed) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Please accept the consent checkbox to verify your identity.'),
          backgroundColor: Colors.red,
        ),
      );
      return;
    }

    if (!_formKey.currentState!.validate()) return;

    setState(() => _isSubmitting = true);

    try {
      final token = await TokenStorage.getAccessToken();
      if (token == null || token.isEmpty) {
        throw Exception('Not authenticated. Please log in first.');
      }

      final y = _selectedDob!.year.toString().padLeft(4, '0');
      final m = _selectedDob!.month.toString().padLeft(2, '0');
      final d = _selectedDob!.day.toString().padLeft(2, '0');
      final dobStr = '$y-$m-$d';

      if (!_hasProfileDob) {
        await ApiClient.updateProfile(
          accessToken: token,
          dateOfBirth: dobStr,
          dobSource: 'MANUAL',
        );
      }

      final requestedRole = _selectedDesignation == 'Teaching Assistant'
          ? 'ASSISTANT'
          : 'PROFESSOR';

      final primaryFile = _selectedFiles.isNotEmpty ? _selectedFiles.first : null;
      final appRes = await ApiClient.applyEducatorApplication(
        accessToken: token,
        requestedRole: requestedRole,
        dateOfBirth: dobStr,
        institutionName: _institutionController.text.trim(),
        institutionId: _selectedInstitutionId,
        departmentId: _selectedDepartmentId,
        designation: _selectedDesignation,
        subjectExpertise: _subjectController.text.trim(),
        bio: _bioController.text.trim(),
        supervisorEmail: _requiresSupervisor
            ? _supervisorEmailController.text.trim()
            : null,
        consent: _consentAgreed,
        documentType: _selectedDocType,
        documentBytes: primaryFile?.bytes,
        documentFilename: primaryFile?.name,
      );

      final appId = appRes['id']?.toString();
      if (appId != null && _selectedFiles.length > 1) {
        final secondFile = _selectedFiles[1];
        if (secondFile.bytes != null) {
          await ApiClient.uploadEducatorDocument(
            accessToken: token,
            applicationId: appId,
            fileBytes: secondFile.bytes!,
            filename: secondFile.name,
            documentType: _selectedDocType,
          );
        }
      }

      if (!mounted) return;

      await showDialog<void>(
        context: context,
        barrierDismissible: false,
        builder: (ctx) => AlertDialog(
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
          title: Row(
            children: const [
              Icon(Icons.hourglass_top_rounded, color: Colors.purple, size: 28),
              SizedBox(width: 10),
              Text('Application Submitted'),
            ],
          ),
          content: const Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'Your educator application is under admin review.',
                style: TextStyle(fontSize: 14, fontWeight: FontWeight.bold, height: 1.4),
              ),
              SizedBox(height: 10),
              Text(
                'Once approved by an administrator, your educator role and class code will become active.',
                style: TextStyle(fontSize: 13, height: 1.4),
              ),
            ],
          ),
          actions: [
            FilledButton(
              style: FilledButton.styleFrom(backgroundColor: Colors.purple),
              onPressed: () {
                Navigator.of(ctx).pop();
                Navigator.of(context).pop(true);
              },
              child: const Text('Understood'),
            ),
          ],
        ),
      );
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(e.toString().replaceAll('Exception: ', '').trim()),
          backgroundColor: Colors.red.shade700,
        ),
      );
    } finally {
      if (mounted) setState(() => _isSubmitting = false);
    }
  }

  Future<void> _handleProvideInfo() async {
    final appId = _existingApplication?['id']?.toString();
    if (appId == null) return;
    setState(() => _isSubmittingInfo = true);
    try {
      final token = await TokenStorage.getAccessToken();
      if (token == null || token.isEmpty) return;
      final file = _selectedFiles.isNotEmpty ? _selectedFiles.first : null;
      await ApiClient.provideMoreEducatorInfo(
        accessToken: token,
        applicationId: appId,
        message: _provideInfoController.text.trim(),
        fileBytes: file?.bytes,
        filename: file?.name,
        documentType: _selectedDocType,
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Information submitted! Application status is now PENDING.'),
          backgroundColor: Color(0xFF10B981),
        ),
      );
      _loadUserProfile();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Submission failed: ${e.toString().replaceAll('Exception: ', '')}'),
          backgroundColor: Colors.red.shade700,
        ),
      );
    } finally {
      if (mounted) setState(() => _isSubmittingInfo = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_isLoadingUser) {
      return Scaffold(
        appBar: AppBar(title: const Text('Become an Educator')),
        body: const Center(child: CircularProgressIndicator()),
      );
    }

    final age = _computedAge;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Become an Educator'),
        elevation: 0,
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 600),
              child: Form(
                key: _formKey,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    // Banner Header
                    Container(
                      padding: const EdgeInsets.all(22),
                      decoration: BoxDecoration(
                        gradient: LinearGradient(
                          colors: [
                            Colors.purple.shade900,
                            Colors.purple.shade700,
                          ],
                          begin: Alignment.topLeft,
                          end: Alignment.bottomRight,
                        ),
                        borderRadius: BorderRadius.circular(20),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            children: [
                              Container(
                                padding: const EdgeInsets.all(10),
                                decoration: BoxDecoration(
                                  color: Colors.white24,
                                  borderRadius: BorderRadius.circular(12),
                                ),
                                child: const Icon(
                                  Icons.school_rounded,
                                  color: Colors.white,
                                  size: 28,
                                ),
                              ),
                              const SizedBox(width: 14),
                              const Expanded(
                                child: Text(
                                  'Join AlgoVerse Faculty',
                                  style: TextStyle(
                                    color: Colors.white,
                                    fontSize: 20,
                                    fontWeight: FontWeight.bold,
                                  ),
                                ),
                              ),
                            ],
                          ),
                          const SizedBox(height: 12),
                          const Text(
                            'Empower your students with live algorithm visualizations, track student bottlenecks, and assign custom homework sets.',
                            style: TextStyle(
                              color: Colors.white70,
                              fontSize: 13,
                              height: 1.4,
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 24),

                    // Needs Info Action Banner
                    if (_existingApplication != null && _existingApplication?['status'] == 'NEEDS_INFO') ...[
                      Container(
                        padding: const EdgeInsets.all(16),
                        decoration: BoxDecoration(
                          color: const Color(0xFFFFFBEB),
                          borderRadius: BorderRadius.circular(16),
                          border: Border.all(color: const Color(0xFFFDE68A), width: 1.5),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              children: const [
                                Icon(Icons.info_outline, color: Color(0xFFD97706), size: 22),
                                SizedBox(width: 8),
                                Expanded(
                                  child: Text(
                                    'Action Needed: Additional Info Requested',
                                    style: TextStyle(
                                      fontWeight: FontWeight.bold,
                                      fontSize: 15,
                                      color: Color(0xFF92400E),
                                    ),
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: 8),
                            Text(
                              _existingApplication?['admin_feedback'] ?? 'Please provide the requested details or updated documentation.',
                              style: const TextStyle(fontSize: 13, color: Color(0xFF78350F), height: 1.4),
                            ),
                            const SizedBox(height: 12),
                            TextField(
                              controller: _provideInfoController,
                              maxLines: 2,
                              decoration: InputDecoration(
                                hintText: 'Type your reply or explanation here...',
                                filled: true,
                                fillColor: Colors.white,
                                border: OutlineInputBorder(borderRadius: BorderRadius.circular(10)),
                              ),
                            ),
                            const SizedBox(height: 10),
                            Row(
                              children: [
                                OutlinedButton.icon(
                                  onPressed: _isPickingFile ? null : _pickDocumentFile,
                                  icon: const Icon(Icons.upload_file, size: 16),
                                  label: Text(_selectedFiles.isEmpty ? 'Attach Document' : 'Change Document (${_selectedFiles.length})'),
                                ),
                                const Spacer(),
                                FilledButton(
                                  style: FilledButton.styleFrom(backgroundColor: const Color(0xFFD97706)),
                                  onPressed: _isSubmittingInfo ? null : _handleProvideInfo,
                                  child: _isSubmittingInfo
                                      ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                                      : const Text('Submit Info'),
                                ),
                              ],
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 20),
                    ] else if (_existingApplication != null && _existingApplication?['status'] == 'PENDING') ...[
                      Container(
                        padding: const EdgeInsets.all(16),
                        decoration: BoxDecoration(
                          color: Colors.blue.shade50,
                          borderRadius: BorderRadius.circular(16),
                          border: Border.all(color: Colors.blue.shade200),
                        ),
                        child: Row(
                          children: const [
                            Icon(Icons.hourglass_empty, color: Colors.blue),
                            SizedBox(width: 12),
                            Expanded(
                              child: Text(
                                'You already have an educator application pending admin review.',
                                style: TextStyle(color: Colors.blue, fontWeight: FontWeight.w600),
                              ),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 20),
                    ],

                    // Institution Name Field
                    _buildLabel('Institution / University *'),
                    TextFormField(
                      controller: _institutionController,
                      decoration: _inputDecoration(
                        hint: 'e.g. Stanford University, MIT, VIT',
                        prefixIcon: Icons.account_balance_outlined,
                      ),
                      validator: (value) {
                        if (value == null || value.trim().isEmpty) {
                          return 'Please enter your university or institution name';
                        }
                        return null;
                      },
                    ),
                    const SizedBox(height: 18),

                    // Date of Birth Field
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        _buildLabel('Date of Birth *'),
                        if (_hasProfileDob)
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                            decoration: BoxDecoration(
                              color: Colors.purple.shade50,
                              borderRadius: BorderRadius.circular(8),
                              border: Border.all(color: Colors.purple.shade200),
                            ),
                            child: const Text(
                              'From your profile',
                              style: TextStyle(
                                fontSize: 11,
                                fontWeight: FontWeight.bold,
                                color: Colors.purple,
                              ),
                            ),
                          ),
                      ],
                    ),
                    if (_hasProfileDob) ...[
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                        decoration: BoxDecoration(
                          border: Border.all(color: Colors.purple.shade200),
                          borderRadius: BorderRadius.circular(14),
                          color: Colors.purple.shade50.withValues(alpha: 0.3),
                        ),
                        child: Row(
                          children: [
                            const Icon(Icons.cake_outlined, color: Colors.purple, size: 20),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Text(
                                _selectedDob != null
                                    ? '${_selectedDob!.year}-${_selectedDob!.month.toString().padLeft(2, '0')}-${_selectedDob!.day.toString().padLeft(2, '0')} (Age: $age)'
                                    : 'Profile DOB',
                                style: const TextStyle(
                                  fontSize: 14,
                                  fontWeight: FontWeight.w600,
                                  color: Color(0xFF1E293B),
                                ),
                              ),
                            ),
                            TextButton.icon(
                              onPressed: () async {
                                if (_isDobLocked) {
                                  ScaffoldMessenger.of(context).showSnackBar(
                                    const SnackBar(
                                      content: Text('Contact admin to change date of birth.'),
                                      backgroundColor: Colors.orange,
                                    ),
                                  );
                                  return;
                                }
                                await context.push(AppRoutes.editProfile, extra: _userData);
                                _loadUserProfile();
                              },
                              icon: Icon(
                                _isDobLocked ? Icons.lock_rounded : Icons.edit_outlined,
                                size: 14,
                                color: _isDobLocked ? Colors.amber.shade800 : Colors.purple,
                              ),
                              label: Text(
                                _isDobLocked ? 'Locked' : 'Edit in profile',
                                style: TextStyle(
                                  fontSize: 12,
                                  color: _isDobLocked ? Colors.amber.shade800 : Colors.purple,
                                  fontWeight: FontWeight.bold,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ] else ...[
                      InkWell(
                        onTap: _pickDateOfBirth,
                        borderRadius: BorderRadius.circular(14),
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
                          decoration: BoxDecoration(
                            border: Border.all(
                              color: _selectedDob == null ? Colors.grey.shade400 : Colors.purple.shade400,
                              width: _selectedDob == null ? 1 : 1.5,
                            ),
                            borderRadius: BorderRadius.circular(14),
                            color: Colors.grey.shade50,
                          ),
                          child: Row(
                            children: [
                              const Icon(Icons.cake_outlined, color: Colors.purple, size: 20),
                              const SizedBox(width: 12),
                              Expanded(
                                child: Text(
                                  _selectedDob != null
                                      ? '${_selectedDob!.year}-${_selectedDob!.month.toString().padLeft(2, '0')}-${_selectedDob!.day.toString().padLeft(2, '0')} (Age: $age)'
                                      : 'Select Date of Birth (Required)',
                                  style: TextStyle(
                                    fontSize: 14,
                                    color: _selectedDob != null ? const Color(0xFF1E293B) : Colors.grey.shade600,
                                    fontWeight: _selectedDob != null ? FontWeight.w600 : FontWeight.normal,
                                  ),
                                  overflow: TextOverflow.ellipsis,
                                ),
                              ),
                              const SizedBox(width: 8),
                              const Icon(Icons.calendar_month_rounded, size: 18, color: Colors.purple),
                            ],
                          ),
                        ),
                      ),
                    ],
                    const SizedBox(height: 18),

                    // Age Gate Notice Banner (if under 25)
                    if (_isUnder25) ...[
                      Container(
                        padding: const EdgeInsets.all(14),
                        decoration: BoxDecoration(
                          color: Colors.amber.shade50,
                          borderRadius: BorderRadius.circular(14),
                          border: Border.all(color: Colors.amber.shade300),
                        ),
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Icon(Icons.shield_outlined, color: Colors.amber.shade900, size: 22),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    'Teaching Assistant (TA) Pathway Required',
                                    style: TextStyle(
                                      fontSize: 13,
                                      fontWeight: FontWeight.bold,
                                      color: const Color(0xFF78350F),
                                    ),
                                  ),
                                  const SizedBox(height: 4),
                                  Text(
                                    'Educators under 25 years old ($age yrs) must register through the Teaching Assistant pathway with supervisor professor approval.',
                                    style: TextStyle(
                                      fontSize: 12,
                                      color: Colors.amber.shade900,
                                      height: 1.3,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 18),
                    ],

                    // Designation Dropdown
                    _buildLabel('Designation / Academic Role *'),
                    DropdownButtonFormField<String>(
                      initialValue: _selectedDesignation,
                      isExpanded: true,
                      decoration: _inputDecoration(
                        hint: 'Select designation',
                        prefixIcon: Icons.badge_outlined,
                      ),
                      items: _allDesignations.map((d) {
                        final isDisabled = _isUnder25 && d != 'Teaching Assistant';
                        return DropdownMenuItem<String>(
                          value: d,
                          enabled: !isDisabled,
                          child: Text(
                            d + (isDisabled ? ' (Requires age ≥ 25)' : ''),
                            style: TextStyle(
                              color: isDisabled ? Colors.grey : const Color(0xFF1E293B),
                              fontSize: 14,
                            ),
                          ),
                        );
                      }).toList(),
                      onChanged: _isUnder25
                          ? null
                          : (val) {
                              if (val != null) {
                                setState(() => _selectedDesignation = val);
                              }
                            },
                    ),
                    const SizedBox(height: 18),

                    // Supervisor Email Field (Shown if under 25 or TA)
                    if (_requiresSupervisor) ...[
                      _buildLabel('Supervising Professor Email *'),
                      TextFormField(
                        controller: _supervisorEmailController,
                        keyboardType: TextInputType.emailAddress,
                        decoration: _inputDecoration(
                          hint: 'e.g. professor@university.edu',
                          prefixIcon: Icons.email_outlined,
                        ),
                        validator: (value) {
                          if (!_requiresSupervisor) return null;
                          if (value == null || value.trim().isEmpty) {
                            return 'Please enter your supervising professor\'s email address';
                          }
                          if (!value.contains('@') || !value.contains('.')) {
                            return 'Please enter a valid email address';
                          }
                          return null;
                        },
                      ),
                      const SizedBox(height: 6),
                      Text(
                        'Your supervisor must have an active Educator account on AlgoVerse to approve your request.',
                        style: TextStyle(fontSize: 11, color: Colors.grey.shade600),
                      ),
                      const SizedBox(height: 18),
                    ],

                    // Subject Expertise Field
                    _buildLabel('Subject / Domain Expertise *'),
                    TextFormField(
                      controller: _subjectController,
                      decoration: _inputDecoration(
                        hint: 'e.g. Data Structures & Algorithms, Graph Theory',
                        prefixIcon: Icons.code_rounded,
                      ),
                      validator: (value) {
                        if (value == null || value.trim().isEmpty) {
                          return 'Please enter your teaching domain or expertise';
                        }
                        return null;
                      },
                    ),
                    const SizedBox(height: 18),

                    // Professional Bio Field
                    _buildLabel('Professional Bio (Optional)'),
                    TextFormField(
                      controller: _bioController,
                      maxLines: 3,
                      decoration: InputDecoration(
                        hintText: 'Brief summary of your teaching background, lab, or research focus...',
                        hintStyle: TextStyle(color: Colors.grey.shade400, fontSize: 13),
                        filled: true,
                        fillColor: Colors.grey.shade50,
                        border: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(14),
                          borderSide: BorderSide(color: Colors.grey.shade300),
                        ),
                        enabledBorder: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(14),
                          borderSide: BorderSide(color: Colors.grey.shade300),
                        ),
                      ),
                    ),
                    const SizedBox(height: 24),

                    // Verification Evidence section
                    const Divider(height: 36),
                    Row(
                      children: [
                        Icon(Icons.badge_outlined, color: Colors.purple.shade700, size: 22),
                        const SizedBox(width: 8),
                        const Expanded(
                          child: Text(
                            'Verification Evidence *',
                            style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: Color(0xFF1E293B)),
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),

                    if (_hasVerifiedCollegeEmail) ...[
                      Container(
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(
                          color: const Color(0xFFECFDF5),
                          borderRadius: BorderRadius.circular(12),
                          border: Border.all(color: const Color(0xFFA7F3D0)),
                        ),
                        child: Row(
                          children: [
                            const Icon(Icons.check_circle_rounded, color: Color(0xFF059669), size: 20),
                            const SizedBox(width: 10),
                            Expanded(
                              child: Text(
                                'Institution email verified: ${_userInstitution?['college_email'] ?? ''}. Document upload is optional.',
                                style: const TextStyle(fontSize: 12, color: Color(0xFF065F46), fontWeight: FontWeight.w600),
                              ),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 10),
                    ],

                    // Privacy notice banner
                    Container(
                      width: double.infinity,
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: Colors.blue.shade50,
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(color: Colors.blue.shade200),
                      ),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Icon(Icons.shield_outlined, color: Colors.blue.shade700, size: 20),
                          const SizedBox(width: 10),
                          Expanded(
                            child: Text(
                              'Recommended: Upload your Faculty ID Card or verify your institution email. Masked Aadhaar (only last 4 digits visible) is also accepted. Stored in encrypted storage and deleted 30 days after review.',
                              style: TextStyle(fontSize: 12, color: Colors.blue.shade900, height: 1.4),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 14),

                    // Document Type Dropdown
                    _buildLabel('Document Type *'),
                    DropdownButtonFormField<String>(
                      initialValue: _selectedDocType,
                      isExpanded: true,
                      decoration: _inputDecoration(
                        hint: 'Select Document Type',
                        prefixIcon: Icons.document_scanner_rounded,
                      ),
                      items: _documentTypeLabels.entries.map((entry) {
                        return DropdownMenuItem<String>(
                          value: entry.key,
                          child: Text(
                            entry.value,
                            style: const TextStyle(fontSize: 13, color: Color(0xFF1E293B)),
                            overflow: TextOverflow.ellipsis,
                          ),
                        );
                      }).toList(),
                      onChanged: (val) {
                        if (val != null) setState(() => _selectedDocType = val);
                      },
                    ),
                    const SizedBox(height: 14),

                    // File upload button & chip area
                    _buildLabel('Attach ID Document (Max 2 files, up to 5 MB each) *'),
                    if (_selectedFiles.isNotEmpty) ...[
                      Column(
                        children: _selectedFiles.asMap().entries.map((entry) {
                          final idx = entry.key;
                          final file = entry.value;
                          final isPdf = file.extension?.toLowerCase() == 'pdf';
                          return Container(
                            margin: const EdgeInsets.only(bottom: 8),
                            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                            decoration: BoxDecoration(
                              color: Colors.purple.shade50,
                              borderRadius: BorderRadius.circular(12),
                              border: Border.all(color: Colors.purple.shade200),
                            ),
                            child: Row(
                              children: [
                                Icon(
                                  isPdf ? Icons.picture_as_pdf_rounded : Icons.image_rounded,
                                  color: isPdf ? Colors.red.shade700 : Colors.purple.shade700,
                                  size: 24,
                                ),
                                const SizedBox(width: 10),
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text(
                                        file.name,
                                        style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
                                        maxLines: 1,
                                        overflow: TextOverflow.ellipsis,
                                      ),
                                      Text(
                                        _formatFileSize(file.size),
                                        style: TextStyle(fontSize: 11, color: Colors.grey.shade600),
                                      ),
                                    ],
                                  ),
                                ),
                                IconButton(
                                  icon: const Icon(Icons.close_rounded, size: 18, color: Colors.red),
                                  tooltip: 'Remove',
                                  onPressed: () => _removeDocumentFile(idx),
                                ),
                              ],
                            ),
                          );
                        }).toList(),
                      ),
                    ],

                    if (_selectedFiles.length < 2)
                      SizedBox(
                        width: double.infinity,
                        child: OutlinedButton.icon(
                          onPressed: _isPickingFile ? null : _pickDocumentFile,
                          style: OutlinedButton.styleFrom(
                            foregroundColor: Colors.purple.shade700,
                            side: BorderSide(color: Colors.purple.shade300),
                            padding: const EdgeInsets.symmetric(vertical: 12),
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                          ),
                          icon: _isPickingFile
                              ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2))
                              : const Icon(Icons.upload_file_rounded, size: 20),
                          label: Text(
                            _selectedFiles.isEmpty ? 'Choose File (JPEG, PNG, PDF)' : 'Add Another File (Max 2)',
                            style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
                          ),
                        ),
                      ),

                    if (_fileError != null) ...[
                      const SizedBox(height: 6),
                      Text(
                        _fileError!,
                        style: TextStyle(color: Colors.red.shade700, fontSize: 12),
                      ),
                    ],

                    const SizedBox(height: 14),

                    // Consent Checkbox
                    InkWell(
                      onTap: () => setState(() => _consentAgreed = !_consentAgreed),
                      borderRadius: BorderRadius.circular(8),
                      child: Padding(
                        padding: const EdgeInsets.symmetric(vertical: 4),
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            SizedBox(
                              width: 24,
                              height: 24,
                              child: Checkbox(
                                value: _consentAgreed,
                                activeColor: Colors.purple.shade700,
                                onChanged: (val) => setState(() => _consentAgreed = val ?? false),
                              ),
                            ),
                            const SizedBox(width: 10),
                            Expanded(
                              child: Text(
                                'I consent to AlgoVerse admins viewing this document only to verify my educator application.',
                                style: TextStyle(
                                  fontSize: 12,
                                  color: Colors.grey.shade800,
                                  height: 1.3,
                                  fontWeight: FontWeight.w500,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),

                    const SizedBox(height: 28),

                    // Submit Button
                    SizedBox(
                      height: 52,
                      child: FilledButton.icon(
                        onPressed: _canSubmit ? _submit : null,
                        style: FilledButton.styleFrom(
                          backgroundColor: Colors.purple.shade700,
                          disabledBackgroundColor: Colors.grey.shade300,
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(14),
                          ),
                        ),
                        icon: _isSubmitting
                            ? const SizedBox(
                                width: 20,
                                height: 20,
                                child: CircularProgressIndicator(
                                  strokeWidth: 2,
                                  color: Colors.white,
                                ),
                              )
                            : const Icon(Icons.check_circle_outline_rounded),
                        label: Text(
                          _isSubmitting
                              ? 'Processing Application...'
                              : (_requiresSupervisor
                                  ? 'Submit TA Application for Review'
                                  : 'Create Educator Profile & Get Class Code'),
                          style: const TextStyle(
                            fontSize: 15,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildLabel(String text) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: Text(
        text,
        style: TextStyle(
          fontWeight: FontWeight.bold,
          fontSize: 13,
          color: Colors.grey.shade800,
        ),
      ),
    );
  }

  InputDecoration _inputDecoration({
    required String hint,
    required IconData prefixIcon,
  }) {
    return InputDecoration(
      hintText: hint,
      hintStyle: TextStyle(color: Colors.grey.shade400, fontSize: 13),
      prefixIcon: Icon(prefixIcon, size: 20),
      filled: true,
      fillColor: Colors.grey.shade50,
      contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(14),
        borderSide: BorderSide(color: Colors.grey.shade300),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(14),
        borderSide: BorderSide(color: Colors.grey.shade300),
      ),
    );
  }
}
