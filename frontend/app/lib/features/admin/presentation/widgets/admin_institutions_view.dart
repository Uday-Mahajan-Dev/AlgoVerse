import 'package:flutter/material.dart';
import '../../../../core/network/api_client.dart';
import '../../../../core/storage/token_storage.dart';

class AdminInstitutionsView extends StatefulWidget {
  const AdminInstitutionsView({super.key});

  @override
  State<AdminInstitutionsView> createState() => AdminInstitutionsViewState();
}

class AdminInstitutionsViewState extends State<AdminInstitutionsView>
    with SingleTickerProviderStateMixin {
  late TabController _tabController;

  // Pending Requests State
  bool _isLoadingPending = true;
  String? _errorPending;
  List<dynamic> _pendingRequests = [];

  // Verified Colleges State
  bool _isLoadingVerified = true;
  String? _errorVerified;
  List<dynamic> _verifiedColleges = [];
  final TextEditingController _collegesSearchController = TextEditingController();

  // Universities State
  bool _isLoadingUniversities = true;
  String? _errorUniversities;
  List<dynamic> _universities = [];

  final Set<String> _processingIds = {};

  @override
  void initState() {
    super.initState();
    _tabController = TabController(length: 3, vsync: this);
    reload();
  }

  @override
  void dispose() {
    _tabController.dispose();
    _collegesSearchController.dispose();
    super.dispose();
  }

  void reload() {
    _loadPendingRequests();
    _loadVerifiedColleges();
    _loadUniversities();
  }

  // ==========================================
  // 1. Pending Requests Logic
  // ==========================================

  Future<void> _loadPendingRequests() async {
    setState(() {
      _isLoadingPending = true;
      _errorPending = null;
    });

    try {
      final token = await TokenStorage.getAccessToken();
      final list = await ApiClient.adminGetInstitutions(
        status: 'PENDING',
        accessToken: token,
      );
      if (!mounted) return;
      setState(() {
        _pendingRequests = list;
        _isLoadingPending = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _errorPending = e.toString().replaceFirst('Exception: ', '');
        _isLoadingPending = false;
      });
    }
  }

  Future<void> _approveInstitution(String id, String name) async {
    final reasonCtrl = TextEditingController(text: 'Verified official campus records');
    final confirm = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text('Approve $name'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Approve this institution to make it visible to all students and faculty in college pickers:',
              style: TextStyle(fontSize: 13),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: reasonCtrl,
              decoration: const InputDecoration(
                labelText: 'Approval Note / Reason',
                border: OutlineInputBorder(),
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
            style: FilledButton.styleFrom(backgroundColor: Colors.green),
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('Approve'),
          ),
        ],
      ),
    );

    if (confirm != true) return;
    setState(() => _processingIds.add(id));

    try {
      final token = await TokenStorage.getAccessToken();
      await ApiClient.adminApproveInstitution(
        id: id,
        reason: reasonCtrl.text.trim(),
        accessToken: token,
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('$name approved and activated!'),
          backgroundColor: Colors.green,
        ),
      );
      _loadPendingRequests();
      _loadVerifiedColleges();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Failed: ${e.toString().replaceAll('Exception: ', '')}'),
          backgroundColor: Colors.red.shade700,
        ),
      );
    } finally {
      if (mounted) setState(() => _processingIds.remove(id));
    }
  }

  Future<void> _rejectInstitution(String id, String name) async {
    final reasonCtrl = TextEditingController();
    final confirm = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text('Reject $name'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Specify a reason for rejecting this institution request:',
              style: TextStyle(fontSize: 13),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: reasonCtrl,
              decoration: const InputDecoration(
                labelText: 'Rejection Reason',
                border: OutlineInputBorder(),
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
            style: FilledButton.styleFrom(backgroundColor: Colors.red),
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('Reject'),
          ),
        ],
      ),
    );

    if (confirm != true) return;
    setState(() => _processingIds.add(id));

    try {
      final token = await TokenStorage.getAccessToken();
      await ApiClient.adminRejectInstitution(
        id: id,
        reason: reasonCtrl.text.trim(),
        accessToken: token,
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('$name rejected.'),
          backgroundColor: Colors.orange,
        ),
      );
      _loadPendingRequests();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Failed: ${e.toString().replaceAll('Exception: ', '')}'),
          backgroundColor: Colors.red.shade700,
        ),
      );
    } finally {
      if (mounted) setState(() => _processingIds.remove(id));
    }
  }

  // ==========================================
  // 2. Verified Colleges Logic
  // ==========================================

  Future<void> _loadVerifiedColleges([String? query]) async {
    setState(() {
      _isLoadingVerified = true;
      _errorVerified = null;
    });

    try {
      final token = await TokenStorage.getAccessToken();
      final list = await ApiClient.adminGetInstitutions(
        status: null, // show all non-pending or filter in UI
        query: query,
        accessToken: token,
      );
      if (!mounted) return;
      setState(() {
        _verifiedColleges = list;
        _isLoadingVerified = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _errorVerified = e.toString().replaceFirst('Exception: ', '');
        _isLoadingVerified = false;
      });
    }
  }

  void _openCollegeDetail(Map<String, dynamic> college) {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => _CollegeDetailSheet(
        college: college,
        onChanged: () {
          _loadVerifiedColleges(_collegesSearchController.text);
        },
      ),
    );
  }

  // ==========================================
  // 3. Universities Logic
  // ==========================================

  Future<void> _loadUniversities() async {
    setState(() {
      _isLoadingUniversities = true;
      _errorUniversities = null;
    });

    try {
      final token = await TokenStorage.getAccessToken();
      final list = await ApiClient.adminGetUniversities(accessToken: token);
      if (!mounted) return;
      setState(() {
        _universities = list;
        _isLoadingUniversities = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _errorUniversities = e.toString().replaceFirst('Exception: ', '');
        _isLoadingUniversities = false;
      });
    }
  }

  Future<void> _openAddUniversityDialog([Map<String, dynamic>? existing]) async {
    final nameCtrl = TextEditingController(text: existing?['name']?.toString() ?? '');
    final shortNameCtrl = TextEditingController(text: existing?['short_name']?.toString() ?? '');
    final stateCtrl = TextEditingController(text: existing?['state']?.toString() ?? '');
    final cityCtrl = TextEditingController(text: existing?['city']?.toString() ?? '');
    final websiteCtrl = TextEditingController(text: existing?['website']?.toString() ?? '');

    final isEdit = existing != null;

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(isEdit ? 'Edit University' : 'Add University'),
        content: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(
                controller: nameCtrl,
                decoration: const InputDecoration(
                  labelText: 'University Name *',
                  hintText: 'e.g. University of Mumbai',
                  border: OutlineInputBorder(),
                ),
              ),
              const SizedBox(height: 12),
              TextField(
                controller: shortNameCtrl,
                decoration: const InputDecoration(
                  labelText: 'Short Name / Acronym',
                  hintText: 'e.g. MU',
                  border: OutlineInputBorder(),
                ),
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: cityCtrl,
                      decoration: const InputDecoration(
                        labelText: 'City *',
                        hintText: 'Mumbai',
                        border: OutlineInputBorder(),
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: TextField(
                      controller: stateCtrl,
                      decoration: const InputDecoration(
                        labelText: 'State *',
                        hintText: 'Maharashtra',
                        border: OutlineInputBorder(),
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              TextField(
                controller: websiteCtrl,
                decoration: const InputDecoration(
                  labelText: 'Official Website',
                  hintText: 'https://mu.ac.in',
                  border: OutlineInputBorder(),
                ),
              ),
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () {
              if (nameCtrl.text.trim().isEmpty ||
                  cityCtrl.text.trim().isEmpty ||
                  stateCtrl.text.trim().isEmpty) {
                ScaffoldMessenger.of(ctx).showSnackBar(
                  const SnackBar(content: Text('Name, City, and State are required')),
                );
                return;
              }
              Navigator.of(ctx).pop(true);
            },
            child: Text(isEdit ? 'Save Changes' : 'Create'),
          ),
        ],
      ),
    );

    if (confirmed != true) return;

    try {
      final token = await TokenStorage.getAccessToken();
      if (isEdit) {
        await ApiClient.adminUpdateUniversity(
          id: existing['id'].toString(),
          name: nameCtrl.text.trim(),
          shortName: shortNameCtrl.text.trim(),
          state: stateCtrl.text.trim(),
          city: cityCtrl.text.trim(),
          website: websiteCtrl.text.trim().isNotEmpty ? websiteCtrl.text.trim() : null,
          accessToken: token,
        );
      } else {
        await ApiClient.adminCreateUniversity(
          name: nameCtrl.text.trim(),
          shortName: shortNameCtrl.text.trim(),
          state: stateCtrl.text.trim(),
          city: cityCtrl.text.trim(),
          website: websiteCtrl.text.trim().isNotEmpty ? websiteCtrl.text.trim() : null,
          accessToken: token,
        );
      }
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(isEdit ? 'University updated!' : 'University added successfully!'),
          backgroundColor: Colors.green,
        ),
      );
      _loadUniversities();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Failed: ${e.toString().replaceAll('Exception: ', '')}'),
          backgroundColor: Colors.red.shade700,
        ),
      );
    }
  }

  // ==========================================
  // UI BUILD
  // ==========================================

  @override
  Widget build(BuildContext context) {
    final pendingCount = _pendingRequests.length;

    return Column(
      children: [
        Container(
          color: Colors.white,
          child: TabBar(
            controller: _tabController,
            isScrollable: true,
            tabAlignment: TabAlignment.start,
            labelPadding: const EdgeInsets.symmetric(horizontal: 16),
            labelColor: Colors.indigo,
            unselectedLabelColor: Colors.grey.shade600,
            indicatorColor: Colors.indigo,
            indicatorWeight: 3,
            tabs: [
              Tab(
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Text('Requests'),
                    if (pendingCount > 0) ...[
                      const SizedBox(width: 6),
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                        decoration: BoxDecoration(
                          color: Colors.amber.shade700,
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: Text(
                          '$pendingCount',
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 10,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                      ),
                    ],
                  ],
                ),
              ),
              const Tab(text: 'Colleges'),
              const Tab(text: 'Universities'),
            ],
          ),
        ),
        const Divider(height: 1),
        Expanded(
          child: TabBarView(
            controller: _tabController,
            children: [
              _buildPendingRequestsTab(),
              _buildVerifiedCollegesTab(),
              _buildUniversitiesTab(),
            ],
          ),
        ),
      ],
    );
  }

  // TAB 1: PENDING REQUESTS
  Widget _buildPendingRequestsTab() {
    if (_isLoadingPending) {
      return const Center(child: CircularProgressIndicator());
    }
    if (_errorPending != null) {
      return Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(_errorPending!, style: TextStyle(color: Colors.red.shade700)),
            const SizedBox(height: 8),
            OutlinedButton(onPressed: _loadPendingRequests, child: const Text('Retry')),
          ],
        ),
      );
    }
    if (_pendingRequests.isEmpty) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(Icons.check_circle_outline_rounded, size: 48, color: Colors.green.shade400),
              const SizedBox(height: 12),
              const Text(
                'No pending institution requests',
                style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
              ),
              const SizedBox(height: 4),
              Text(
                'All college requests have been processed.',
                style: TextStyle(color: Colors.grey.shade600, fontSize: 13),
              ),
            ],
          ),
        ),
      );
    }

    return RefreshIndicator(
      onRefresh: _loadPendingRequests,
      child: ListView.separated(
        padding: const EdgeInsets.all(16),
        itemCount: _pendingRequests.length,
        separatorBuilder: (_, index) => const SizedBox(height: 12),
        itemBuilder: (ctx, i) {
          final req = _pendingRequests[i] as Map<String, dynamic>;
          final id = req['id'].toString();
          final name = req['name']?.toString() ?? '';
          final city = req['city']?.toString() ?? '';
          final state = req['state']?.toString() ?? '';
          final univName = req['university_name']?.toString();
          final domains = (req['email_domains'] as List<dynamic>?)?.join(', ') ?? '';
          final isProcessing = _processingIds.contains(id);

          return Card(
            elevation: 0,
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(16),
              side: BorderSide(color: Colors.grey.shade300),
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
                        backgroundColor: Colors.amber.shade100,
                        child: Icon(Icons.school_rounded, color: Colors.amber.shade900),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              name,
                              style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
                            ),
                            const SizedBox(height: 2),
                            Text(
                              '$city, $state${univName != null ? ' • $univName' : ''}',
                              style: TextStyle(color: Colors.grey.shade600, fontSize: 12),
                            ),
                          ],
                        ),
                      ),
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                        decoration: BoxDecoration(
                          color: Colors.amber.shade50,
                          borderRadius: BorderRadius.circular(8),
                          border: Border.all(color: Colors.amber.shade300),
                        ),
                        child: Text(
                          'PENDING',
                          style: TextStyle(
                            fontSize: 10,
                            fontWeight: FontWeight.bold,
                            color: Colors.amber.shade900,
                          ),
                        ),
                      ),
                    ],
                  ),
                  if (domains.isNotEmpty) ...[
                    const SizedBox(height: 10),
                    Row(
                      children: [
                        const Icon(Icons.alternate_email_rounded, size: 14, color: Colors.grey),
                        const SizedBox(width: 6),
                        Expanded(
                          child: Text(
                            'Accepted Domains: $domains',
                            style: TextStyle(fontSize: 12, color: Colors.grey.shade700),
                          ),
                        ),
                      ],
                    ),
                  ],
                  const SizedBox(height: 14),
                  const Divider(height: 1),
                  const SizedBox(height: 10),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.end,
                    children: [
                      OutlinedButton.icon(
                        onPressed: isProcessing ? null : () => _rejectInstitution(id, name),
                        icon: const Icon(Icons.close_rounded, size: 16),
                        label: const Text('Reject'),
                        style: OutlinedButton.styleFrom(
                          foregroundColor: Colors.red.shade700,
                          side: BorderSide(color: Colors.red.shade200),
                        ),
                      ),
                      const SizedBox(width: 10),
                      FilledButton.icon(
                        onPressed: isProcessing ? null : () => _approveInstitution(id, name),
                        icon: const Icon(Icons.check_rounded, size: 16),
                        label: const Text('Approve'),
                        style: FilledButton.styleFrom(backgroundColor: Colors.green),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }

  // TAB 2: VERIFIED COLLEGES
  Widget _buildVerifiedCollegesTab() {
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
          child: TextField(
            controller: _collegesSearchController,
            decoration: InputDecoration(
              hintText: 'Search college, city, or state...',
              prefixIcon: const Icon(Icons.search_rounded, size: 20),
              suffixIcon: _collegesSearchController.text.isNotEmpty
                  ? IconButton(
                      icon: const Icon(Icons.clear_rounded, size: 18),
                      onPressed: () {
                        _collegesSearchController.clear();
                        _loadVerifiedColleges();
                      },
                    )
                  : null,
              filled: true,
              fillColor: Colors.grey.shade100,
              contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
              border: OutlineInputBorder(
                borderRadius: BorderRadius.circular(12),
                borderSide: BorderSide.none,
              ),
            ),
            onSubmitted: (val) => _loadVerifiedColleges(val),
          ),
        ),
        Expanded(
          child: _isLoadingVerified
              ? const Center(child: CircularProgressIndicator())
              : _errorVerified != null
                  ? Center(
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Text(_errorVerified!, style: TextStyle(color: Colors.red.shade700)),
                          const SizedBox(height: 8),
                          OutlinedButton(
                            onPressed: () => _loadVerifiedColleges(_collegesSearchController.text),
                            child: const Text('Retry'),
                          ),
                        ],
                      ),
                    )
                  : _verifiedColleges.isEmpty
                      ? const Center(child: Text('No colleges found'))
                      : RefreshIndicator(
                          onRefresh: () => _loadVerifiedColleges(_collegesSearchController.text),
                          child: ListView.separated(
                            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                            itemCount: _verifiedColleges.length,
                            separatorBuilder: (_, index) => const SizedBox(height: 10),
                            itemBuilder: (ctx, i) {
                              final col = _verifiedColleges[i] as Map<String, dynamic>;
                              final name = col['name']?.toString() ?? '';
                              final city = col['city']?.toString() ?? '';
                              final state = col['state']?.toString() ?? '';
                              final status = col['status']?.toString() ?? 'VERIFIED';
                              final deptsCount = (col['departments'] as List<dynamic>?)?.length ?? 0;
                              final isSuspended = status == 'SUSPENDED';

                              return Card(
                                elevation: 0,
                                shape: RoundedRectangleBorder(
                                  borderRadius: BorderRadius.circular(14),
                                  side: BorderSide(
                                    color: isSuspended ? Colors.red.shade200 : Colors.grey.shade300,
                                  ),
                                ),
                                child: ListTile(
                                  contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
                                  leading: CircleAvatar(
                                    backgroundColor: isSuspended
                                        ? Colors.red.shade50
                                        : Colors.indigo.withValues(alpha: 0.1),
                                    child: Icon(
                                      Icons.account_balance_rounded,
                                      color: isSuspended ? Colors.red : Colors.indigo,
                                      size: 20,
                                    ),
                                  ),
                                  title: Text(
                                    name,
                                    style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
                                  ),
                                  subtitle: Text(
                                    '$city, $state • $deptsCount departments',
                                    style: TextStyle(color: Colors.grey.shade600, fontSize: 12),
                                  ),
                                  trailing: Row(
                                    mainAxisSize: MainAxisSize.min,
                                    children: [
                                      Container(
                                        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                                        decoration: BoxDecoration(
                                          color: isSuspended ? Colors.red.shade50 : Colors.green.shade50,
                                          borderRadius: BorderRadius.circular(8),
                                          border: Border.all(
                                            color: isSuspended ? Colors.red.shade200 : Colors.green.shade200,
                                          ),
                                        ),
                                        child: Text(
                                          status,
                                          style: TextStyle(
                                            fontSize: 10,
                                            fontWeight: FontWeight.bold,
                                            color: isSuspended ? Colors.red.shade700 : Colors.green.shade700,
                                          ),
                                        ),
                                      ),
                                      const SizedBox(width: 6),
                                      const Icon(Icons.chevron_right_rounded, color: Colors.grey),
                                    ],
                                  ),
                                  onTap: () => _openCollegeDetail(col),
                                ),
                              );
                            },
                          ),
                        ),
        ),
      ],
    );
  }

  // TAB 3: UNIVERSITIES
  Widget _buildUniversitiesTab() {
    return Scaffold(
      backgroundColor: Colors.transparent,
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () => _openAddUniversityDialog(),
        icon: const Icon(Icons.add_rounded),
        label: const Text('Add University'),
        backgroundColor: Colors.indigo,
      ),
      body: _isLoadingUniversities
          ? const Center(child: CircularProgressIndicator())
          : _errorUniversities != null
              ? Center(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text(_errorUniversities!, style: TextStyle(color: Colors.red.shade700)),
                      const SizedBox(height: 8),
                      OutlinedButton(onPressed: _loadUniversities, child: const Text('Retry')),
                    ],
                  ),
                )
              : _universities.isEmpty
                  ? const Center(child: Text('No universities added yet'))
                  : RefreshIndicator(
                      onRefresh: _loadUniversities,
                      child: ListView.separated(
                        padding: const EdgeInsets.fromLTRB(16, 16, 16, 80),
                        itemCount: _universities.length,
                        separatorBuilder: (_, index) => const SizedBox(height: 10),
                        itemBuilder: (ctx, i) {
                          final u = _universities[i] as Map<String, dynamic>;
                          final name = u['name']?.toString() ?? '';
                          final shortName = u['short_name']?.toString();
                          final city = u['city']?.toString() ?? '';
                          final state = u['state']?.toString() ?? '';
                          final website = u['website']?.toString();

                          return Card(
                            elevation: 0,
                            shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(14),
                              side: BorderSide(color: Colors.grey.shade300),
                            ),
                            child: ListTile(
                              contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
                              leading: CircleAvatar(
                                backgroundColor: Colors.purple.withValues(alpha: 0.1),
                                child: Text(
                                  shortName ?? (name.isNotEmpty ? name[0] : 'U'),
                                  style: const TextStyle(
                                    color: Colors.purple,
                                    fontWeight: FontWeight.bold,
                                    fontSize: 12,
                                  ),
                                ),
                              ),
                              title: Text(
                                name,
                                style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
                              ),
                              subtitle: Text(
                                '$city, $state${website != null ? ' • $website' : ''}',
                                style: TextStyle(color: Colors.grey.shade600, fontSize: 12),
                              ),
                              trailing: IconButton(
                                icon: const Icon(Icons.edit_outlined, size: 20),
                                onPressed: () => _openAddUniversityDialog(u),
                              ),
                            ),
                          );
                        },
                      ),
                    ),
    );
  }
}

// ==============================================================================
// Detail Sheet for a College (Edit, Manage Departments, View/Verify Members)
// ==============================================================================

class _CollegeDetailSheet extends StatefulWidget {
  final Map<String, dynamic> college;
  final VoidCallback onChanged;

  const _CollegeDetailSheet({
    required this.college,
    required this.onChanged,
  });

  @override
  State<_CollegeDetailSheet> createState() => _CollegeDetailSheetState();
}

class _CollegeDetailSheetState extends State<_CollegeDetailSheet> {
  late Map<String, dynamic> _college;
  List<dynamic> _members = [];
  bool _isLoadingMembers = true;
  String? _membersError;
  bool _isProcessingAction = false;

  @override
  void initState() {
    super.initState();
    _college = Map.from(widget.college);
    _loadMembers();
  }

  Future<void> _loadMembers() async {
    setState(() {
      _isLoadingMembers = true;
      _membersError = null;
    });

    try {
      final token = await TokenStorage.getAccessToken();
      final list = await ApiClient.adminGetInstitutionMembers(
        institutionId: _college['id'].toString(),
        accessToken: token,
      );
      if (!mounted) return;
      setState(() {
        _members = list;
        _isLoadingMembers = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _membersError = e.toString().replaceFirst('Exception: ', '');
        _isLoadingMembers = false;
      });
    }
  }

  Future<void> _addDepartment() async {
    final nameCtrl = TextEditingController();
    final codeCtrl = TextEditingController();

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Add Department'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
              controller: nameCtrl,
              decoration: const InputDecoration(
                labelText: 'Department Name *',
                hintText: 'e.g. Information Technology',
                border: OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: codeCtrl,
              decoration: const InputDecoration(
                labelText: 'Department Code *',
                hintText: 'e.g. IT',
                border: OutlineInputBorder(),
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
            onPressed: () {
              if (nameCtrl.text.trim().isEmpty || codeCtrl.text.trim().isEmpty) return;
              Navigator.of(ctx).pop(true);
            },
            child: const Text('Add'),
          ),
        ],
      ),
    );

    if (confirmed != true) return;

    try {
      final token = await TokenStorage.getAccessToken();
      final res = await ApiClient.adminAddDepartment(
        institutionId: _college['id'].toString(),
        name: nameCtrl.text.trim(),
        code: codeCtrl.text.trim(),
        accessToken: token,
      );
      if (!mounted) return;
      setState(() {
        final depts = List<dynamic>.from(_college['departments'] ?? []);
        depts.add(res);
        _college['departments'] = depts;
      });
      widget.onChanged();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Failed: ${e.toString().replaceAll('Exception: ', '')}')),
      );
    }
  }

  Future<void> _deleteDepartment(String deptId, String deptName) async {
    final confirm = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text('Delete $deptName?'),
        content: const Text('Members in this department will remain in the college unassigned to any department.'),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: const Text('Cancel')),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: Colors.red),
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('Delete'),
          ),
        ],
      ),
    );

    if (confirm != true) return;

    try {
      final token = await TokenStorage.getAccessToken();
      await ApiClient.adminDeleteDepartment(
        institutionId: _college['id'].toString(),
        departmentId: deptId,
        accessToken: token,
      );
      if (!mounted) return;
      setState(() {
        final depts = List<dynamic>.from(_college['departments'] ?? []);
        depts.removeWhere((d) => d['id'].toString() == deptId);
        _college['departments'] = depts;
      });
      widget.onChanged();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Failed: ${e.toString().replaceAll('Exception: ', '')}')),
      );
    }
  }

  Future<void> _toggleMemberVerification(Map<String, dynamic> member) async {
    final currentStatus = member['verification']?.toString() ?? 'UNVERIFIED';
    final targetStatus = currentStatus == 'ADMIN_VERIFIED' ? 'UNVERIFIED' : 'ADMIN_VERIFIED';
    final userId = member['user_id'].toString();

    try {
      final token = await TokenStorage.getAccessToken();
      final updated = await ApiClient.adminUpdateMemberVerification(
        institutionId: _college['id'].toString(),
        userId: userId,
        verification: targetStatus,
        accessToken: token,
      );
      if (!mounted) return;
      setState(() {
        final idx = _members.indexWhere((m) => m['user_id'].toString() == userId);
        if (idx != -1) {
          _members[idx] = updated;
        }
      });
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Member verification updated to $targetStatus'),
          backgroundColor: Colors.green,
        ),
      );
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Failed: ${e.toString().replaceAll('Exception: ', '')}')),
      );
    }
  }

  Future<void> _toggleSuspend() async {
    final isSuspended = _college['status'] == 'SUSPENDED';
    setState(() => _isProcessingAction = true);

    try {
      final token = await TokenStorage.getAccessToken();
      if (isSuspended) {
        await ApiClient.adminReactivateInstitution(
          id: _college['id'].toString(),
          accessToken: token,
        );
        setState(() => _college['status'] = 'VERIFIED');
      } else {
        await ApiClient.adminSuspendInstitution(
          id: _college['id'].toString(),
          reason: 'Suspended by admin',
          accessToken: token,
        );
        setState(() => _college['status'] = 'SUSPENDED');
      }
      widget.onChanged();
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(isSuspended ? 'Institution reactivated!' : 'Institution suspended.'),
          backgroundColor: isSuspended ? Colors.green : Colors.orange,
        ),
      );
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Failed: ${e.toString().replaceAll('Exception: ', '')}')),
      );
    } finally {
      if (mounted) setState(() => _isProcessingAction = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final name = _college['name']?.toString() ?? '';
    final city = _college['city']?.toString() ?? '';
    final state = _college['state']?.toString() ?? '';
    final status = _college['status']?.toString() ?? 'VERIFIED';
    final isSuspended = status == 'SUSPENDED';
    final depts = (_college['departments'] as List<dynamic>?) ?? [];

    return Container(
      height: MediaQuery.of(context).size.height * 0.9,
      decoration: const BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      child: SafeArea(
        top: false,
        child: Column(
          children: [
            const SizedBox(height: 12),
            Container(
              width: 44,
              height: 4,
              decoration: BoxDecoration(
                color: Colors.grey.shade400,
                borderRadius: BorderRadius.circular(2),
              ),
            ),
            const SizedBox(height: 16),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 20),
              child: Row(
                children: [
                  CircleAvatar(
                    backgroundColor: isSuspended ? Colors.red.shade50 : Colors.indigo.withValues(alpha: 0.1),
                    child: Icon(
                      Icons.account_balance_rounded,
                      color: isSuspended ? Colors.red : Colors.indigo,
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          name,
                          style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                        Text(
                          '$city, $state • $status',
                          style: TextStyle(color: Colors.grey.shade600, fontSize: 12),
                        ),
                      ],
                    ),
                  ),
                  IconButton(
                    icon: const Icon(Icons.close_rounded),
                    onPressed: () => Navigator.of(context).pop(),
                  ),
                ],
              ),
            ),
            const Divider(height: 1),
            Expanded(
              child: SingleChildScrollView(
                padding: const EdgeInsets.all(20),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    // Departments Header
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text(
                          'Departments (${depts.length})',
                          style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
                        ),
                        TextButton.icon(
                          onPressed: _addDepartment,
                          icon: const Icon(Icons.add_rounded, size: 16),
                          label: const Text('Add Dept'),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    if (depts.isEmpty)
                      Container(
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(
                          color: Colors.grey.shade100,
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: const Text('No departments added yet.', style: TextStyle(fontSize: 12, color: Colors.grey)),
                      )
                    else
                      Wrap(
                        spacing: 8,
                        runSpacing: 8,
                        children: depts.map((d) {
                          final dm = d as Map<String, dynamic>;
                          return Chip(
                            label: Text('${dm['name']} (${dm['code']})', style: const TextStyle(fontSize: 12)),
                            deleteIcon: const Icon(Icons.close_rounded, size: 14),
                            onDeleted: () => _deleteDepartment(dm['id'].toString(), dm['name'].toString()),
                          );
                        }).toList(),
                      ),
                    const SizedBox(height: 24),
                    const Divider(height: 1),
                    const SizedBox(height: 16),

                    // Members Section
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text(
                          'Campus Members (${_members.length})',
                          style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
                        ),
                        IconButton(
                          icon: const Icon(Icons.refresh_rounded, size: 18),
                          onPressed: _loadMembers,
                        ),
                      ],
                    ),
                    const SizedBox(height: 8),
                    if (_isLoadingMembers)
                      const Center(child: Padding(padding: EdgeInsets.all(16), child: CircularProgressIndicator()))
                    else if (_membersError != null)
                      Text(_membersError!, style: TextStyle(color: Colors.red.shade700, fontSize: 12))
                    else if (_members.isEmpty)
                      Container(
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(
                          color: Colors.grey.shade100,
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: const Text('No students or faculty linked yet.', style: TextStyle(fontSize: 12, color: Colors.grey)),
                      )
                    else
                      ListView.separated(
                        shrinkWrap: true,
                        physics: const NeverScrollableScrollPhysics(),
                        itemCount: _members.length,
                        separatorBuilder: (_, index) => const Divider(height: 1),
                        itemBuilder: (ctx, i) {
                          final m = _members[i] as Map<String, dynamic>;
                          final uName = m['user_name']?.toString() ?? 'User';
                          final uEmail = m['user_email']?.toString() ?? '';
                          final verification = m['verification']?.toString() ?? 'UNVERIFIED';
                          final roleInInst = m['role_in_institution']?.toString() ?? 'STUDENT';
                          final isAdminVerified = verification == 'ADMIN_VERIFIED';

                          return ListTile(
                            contentPadding: EdgeInsets.zero,
                            title: Text(uName, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 13)),
                            subtitle: Text('$uEmail • $roleInInst • $verification', style: const TextStyle(fontSize: 11)),
                            trailing: OutlinedButton(
                              style: OutlinedButton.styleFrom(
                                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                                visualDensity: VisualDensity.compact,
                                foregroundColor: isAdminVerified ? Colors.red.shade700 : Colors.green.shade700,
                              ),
                              onPressed: () => _toggleMemberVerification(m),
                              child: Text(
                                isAdminVerified ? 'Revoke' : 'Admin Verify',
                                style: const TextStyle(fontSize: 11),
                              ),
                            ),
                          );
                        },
                      ),
                  ],
                ),
              ),
            ),

            // Footer (Suspend / Reactivate)
            Padding(
              padding: const EdgeInsets.all(16),
              child: SizedBox(
                width: double.infinity,
                child: FilledButton.icon(
                  onPressed: _isProcessingAction ? null : _toggleSuspend,
                  icon: Icon(isSuspended ? Icons.play_arrow_rounded : Icons.pause_rounded),
                  label: Text(isSuspended ? 'Reactivate Institution' : 'Suspend Institution'),
                  style: FilledButton.styleFrom(
                    backgroundColor: isSuspended ? Colors.green : Colors.red,
                    padding: const EdgeInsets.symmetric(vertical: 14),
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
