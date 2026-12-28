"""Arrays course specification (3 levels, 17 lessons, 9 problems)."""

ARRAYS_COURSE = {
    "title": "Data Structures & Algorithms: Arrays",
    "slug": "arrays",
    "summary": "Master array memory layout, in-place manipulation, two pointers, prefix sums, and sliding window patterns.",
    "description": "Master array fundamentals, operations, and classic interview patterns through interactive step-by-step visualizations.",
    "difficulty": "BEGINNER",
    "difficulty_range": "Beginner to Intermediate",
    "topic_category": "Data Structures",
    "display_order": 1,
    "icon": "view_column_rounded",
    "thumbnail_url": "https://images.unsplash.com/photo-1516116211227-bbc13f17316a?w=800&auto=format&fit=crop&q=80",
    "is_published": True,
    "modules": [
        # ======================================================================
        # LEVEL 1: Array Fundamentals
        # ======================================================================
        {
            "title": "Level 1: Array Fundamentals",
            "order_index": 1,
            "level": 1,
            "level_title": "Array Fundamentals",
            "recommended_prerequisites": [],
            "lessons": [
                {
                    "title": "Introduction to Arrays",
                    "slug": "what-is-an-array",
                    "content_type": "CONCEPT",
                    "order_index": 1,
                    "estimated_minutes": 10,
                    "recommended_prerequisites": [],
                    "content_json": {
                        "overview": "An array is a linear data structure that stores elements in contiguous memory locations. Because memory addresses are contiguous, calculating the exact byte location of any item takes constant O(1) time.",
                        "real_world_analogy": "Think of an array like a row of numbered school lockers in a hallway. If locker #0 starts at position 1000 and each locker is 4 feet wide, locker #5 is located exactly at 1000 + 5 * 4 = 1020 feet without checking lockers 1 through 4.",
                        "key_points": [
                            "Contiguous physical memory allocation allows instant address computation: Base + i * ElementSize.",
                            "Direct random access takes O(1) time regardless of array size.",
                            "Homogeneous data typing guarantees uniform byte allocation across every slot.",
                            "Hardware spatial locality enhances CPU cache line prefetching for fast sequential access."
                        ],
                        "code_example": "# Array initialization\nnums = [10, 20, 30, 40, 50]\n# Direct constant-time index access\nval = nums[2]  # Returns 30 in O(1) time",
                        "complexity": {"time": "Access: O(1), Search: O(n)", "space": "O(n)"}
                    }
                },
                {
                    "title": "Array Indexing and Memory Representation",
                    "slug": "array-indexing",
                    "content_type": "CONCEPT",
                    "order_index": 2,
                    "estimated_minutes": 8,
                    "recommended_prerequisites": [],
                    "content_json": {
                        "overview": "Zero-based indexing is standard across modern computing languages. The index represents the offset (distance in element units) from the starting memory address of the array.",
                        "real_world_analogy": "Imagine walking floors in a building: ground floor is 0 steps up, first floor is 1 flight up, and the N-th floor is N flights above ground.",
                        "key_points": [
                            "Index values represent zero-relative distance offsets from the base memory pointer.",
                            "Valid indices strictly range from 0 to N - 1 for an array of length N.",
                            "Off-by-one errors (accessing index N instead of N - 1) are a common source of runtime faults.",
                            "2D array mapping uses row-major formula: index = row * total_columns + column."
                        ],
                        "code_example": "arr = [42, 99, 13, 77]\nfirst = arr[0]                # Offset 0 -> 42\nlast  = arr[len(arr) - 1]     # Offset 3 -> 77",
                        "complexity": {"time": "O(1) address calculation", "space": "O(1)"}
                    }
                },
                {
                    "title": "Traversing an Array",
                    "slug": "array-traversal",
                    "content_type": "VISUALIZATION",
                    "order_index": 3,
                    "estimated_minutes": 15,
                    "recommended_prerequisites": [],
                    "content_json": {
                        "algorithm_name": "arrayTraversal",
                        "description": "Array traversal visits every element sequentially from index 0 to index n - 1, performing an action on each slot.",
                        "default_input": {"array": [5, 3, 8, 1, 9]},
                        "code_snippet": "def traverse(arr):\n    for i in range(len(arr)):\n        visit(arr[i])",
                        "code_snippets": {
                            "python": "def traverse(arr):\n    for i in range(len(arr)):\n        visit(arr[i])",
                            "java": "public void traverse(int[] arr) {\n    for (int i = 0; i < arr.length; i++) {\n        visit(arr[i]);\n    }\n}",
                            "cpp": "void traverse(const vector<int>& arr) {\n    for (int i = 0; i < arr.size(); ++i) {\n        visit(arr[i]);\n    }\n}"
                        },
                        "line_maps": {
                            "python": {"2": 2, "3": 3},
                            "java": {"2": 2, "3": 3},
                            "cpp": {"2": 2, "3": 3}
                        },
                        "complexity": {"time": "O(n)", "space": "O(1)"}
                    }
                },
                {
                    "title": "Insertion in an Array",
                    "slug": "insert-at-position",
                    "content_type": "VISUALIZATION",
                    "order_index": 4,
                    "estimated_minutes": 15,
                    "recommended_prerequisites": [],
                    "content_json": {
                        "algorithm_name": "insertElement",
                        "description": "Inserting an element at an arbitrary position requires shifting elements from the target index to the right by one slot, working backwards from right to left.",
                        "default_input": {"array": [10, 20, 30, 40], "index": 2, "value": 25},
                        "code_snippet": "def insert(arr, index, value):\n    arr.append(None)\n    for i in range(len(arr) - 1, index, -1):\n        arr[i] = arr[i - 1]\n    arr[index] = value\n    return arr",
                        "code_snippets": {
                            "python": "def insert(arr, index, value):\n    arr.append(None)\n    for i in range(len(arr) - 1, index, -1):\n        arr[i] = arr[i - 1]\n    arr[index] = value\n    return arr",
                            "java": "public int[] insert(int[] arr, int index, int value) {\n    int[] res = new int[arr.length + 1];\n    for (int i = 0; i < index; i++) res[i] = arr[i];\n    res[index] = value;\n    for (int i = index; i < arr.length; i++) res[i + 1] = arr[i];\n    return res;\n}",
                            "cpp": "vector<int> insert(vector<int> arr, int index, int value) {\n    arr.insert(arr.begin() + index, value);\n    return arr;\n}"
                        },
                        "line_maps": {
                            "python": {"2": 2, "3": 3, "4": 4, "5": 5},
                            "java": {"2": 2, "3": 3, "4": 4, "5": 5},
                            "cpp": {"2": 2, "3": 3, "4": 4, "5": 5}
                        },
                        "complexity": {"time": "O(n)", "space": "O(1)"}
                    },
                    "problem": {
                        "title": "Insert at Position",
                        "function_name": "insert_at_position",
                        "difficulty": "EASY",
                        "description": (
                            "Given an array `arr`, an index `pos`, and an integer `val`, insert `val` at index `pos` "
                            "by shifting existing elements to the right. Return the resulting array.\n\n"
                            "### Constraints:\n"
                            "- `1 <= arr.length <= 1000`\n"
                            "- `0 <= pos <= arr.length`\n"
                            "- `-10^5 <= val, arr[i] <= 10^5`"
                        ),
                        "starter_code_python": (
                            "def insert_at_position(arr: list[int], pos: int, val: int) -> list[int]:\n"
                            "    # Write your solution below\n"
                            "    pass\n\n"
                            "if __name__ == '__main__':\n"
                            "    import sys\n"
                            "    lines = sys.stdin.read().split()\n"
                            "    if lines:\n"
                            "        n = int(lines[0])\n"
                            "        arr = [int(x) for x in lines[1:n+1]]\n"
                            "        pos = int(lines[n+1])\n"
                            "        val = int(lines[n+2])\n"
                            "        res = insert_at_position(arr, pos, val)\n"
                            "        print(*(res))\n"
                        ),
                        "starter_code_java": (
                            "import java.util.Scanner;\n\n"
                            "public class Main {\n"
                            "    public static int[] insertAtPosition(int[] arr, int pos, int val) {\n"
                            "        // Write your solution below\n"
                            "        return arr;\n"
                            "    }\n\n"
                            "    public static void main(String[] args) {\n"
                            "        Scanner sc = new Scanner(System.in);\n"
                            "        if (!sc.hasNextInt()) return;\n"
                            "        int n = sc.nextInt();\n"
                            "        int[] arr = new int[n];\n"
                            "        for (int i = 0; i < n; i++) arr[i] = sc.nextInt();\n"
                            "        int pos = sc.nextInt();\n"
                            "        int val = sc.nextInt();\n"
                            "        int[] res = insertAtPosition(arr, pos, val);\n"
                            "        for (int i = 0; i < res.length; i++) {\n"
                            "            System.out.print(res[i] + (i < res.length - 1 ? \" \" : \"\"));\n"
                            "        }\n"
                            "        System.out.println();\n"
                            "    }\n"
                            "}\n"
                        ),
                        "starter_code_cpp": (
                            "#include <iostream>\n"
                            "#include <vector>\n"
                            "using namespace std;\n\n"
                            "vector<int> insertAtPosition(vector<int> arr, int pos, int val) {\n"
                            "    // Write your solution below\n"
                            "    return arr;\n"
                            "}\n\n"
                            "int main() {\n"
                            "    int n;\n"
                            "    if (cin >> n) {\n"
                            "        vector<int> arr(n);\n"
                            "        for (int i = 0; i < n; ++i) cin >> arr[i];\n"
                            "        int pos, val;\n"
                            "        cin >> pos >> val;\n"
                            "        vector<int> res = insertAtPosition(arr, pos, val);\n"
                            "        for (int i = 0; i < (int)res.size(); ++i) {\n"
                            "            cout << res[i] << (i < (int)res.size() - 1 ? \" \" : \"\");\n"
                            "        }\n"
                            "        cout << \"\\n\";\n"
                            "    }\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                        "solution_code_python": (
                            "def insert_at_position(arr: list[int], pos: int, val: int) -> list[int]:\n"
                            "    arr.insert(pos, val)\n"
                            "    return arr\n\n"
                            "if __name__ == '__main__':\n"
                            "    import sys\n"
                            "    lines = sys.stdin.read().split()\n"
                            "    if lines:\n"
                            "        n = int(lines[0])\n"
                            "        arr = [int(x) for x in lines[1:n+1]]\n"
                            "        pos = int(lines[n+1])\n"
                            "        val = int(lines[n+2])\n"
                            "        res = insert_at_position(arr, pos, val)\n"
                            "        print(*(res))\n"
                        ),
                        "solution_code_java": (
                            "import java.util.Scanner;\n\n"
                            "public class Main {\n"
                            "    public static int[] insertAtPosition(int[] arr, int pos, int val) {\n"
                            "        int[] res = new int[arr.length + 1];\n"
                            "        for (int i = 0; i < pos; i++) res[i] = arr[i];\n"
                            "        res[pos] = val;\n"
                            "        for (int i = pos; i < arr.length; i++) res[i + 1] = arr[i];\n"
                            "        return res;\n"
                            "    }\n\n"
                            "    public static void main(String[] args) {\n"
                            "        Scanner sc = new Scanner(System.in);\n"
                            "        if (!sc.hasNextInt()) return;\n"
                            "        int n = sc.nextInt();\n"
                            "        int[] arr = new int[n];\n"
                            "        for (int i = 0; i < n; i++) arr[i] = sc.nextInt();\n"
                            "        int pos = sc.nextInt();\n"
                            "        int val = sc.nextInt();\n"
                            "        int[] res = insertAtPosition(arr, pos, val);\n"
                            "        for (int i = 0; i < res.length; i++) {\n"
                            "            System.out.print(res[i] + (i < res.length - 1 ? \" \" : \"\"));\n"
                            "        }\n"
                            "        System.out.println();\n"
                            "    }\n"
                            "}\n"
                        ),
                        "solution_code_cpp": (
                            "#include <iostream>\n"
                            "#include <vector>\n"
                            "using namespace std;\n\n"
                            "vector<int> insertAtPosition(vector<int> arr, int pos, int val) {\n"
                            "    arr.insert(arr.begin() + pos, val);\n"
                            "    return arr;\n"
                            "}\n\n"
                            "int main() {\n"
                            "    int n;\n"
                            "    if (cin >> n) {\n"
                            "        vector<int> arr(n);\n"
                            "        for (int i = 0; i < n; ++i) cin >> arr[i];\n"
                            "        int pos, val;\n"
                            "        cin >> pos >> val;\n"
                            "        vector<int> res = insertAtPosition(arr, pos, val);\n"
                            "        for (int i = 0; i < (int)res.size(); ++i) {\n"
                            "            cout << res[i] << (i < (int)res.size() - 1 ? \" \" : \"\");\n"
                            "        }\n"
                            "        cout << \"\\n\";\n"
                            "    }\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                        "test_cases": [
                            {"stdin": "4\n10 20 30 40\n2\n25", "stdout": "10 20 25 30 40", "is_hidden": False, "explanation": "25 is inserted at index 2, shifting 30 and 40 right."},
                            {"stdin": "3\n1 2 3\n0\n99", "stdout": "99 1 2 3", "is_hidden": False, "explanation": "Insertion at index 0 prepends element."},
                            {"stdin": "3\n1 2 3\n3\n4", "stdout": "1 2 3 4", "is_hidden": False, "explanation": "Insertion at index equal to length appends element."},
                            {"stdin": "1\n5\n0\n1", "stdout": "1 5", "is_hidden": True},
                            {"stdin": "1\n5\n1\n10", "stdout": "5 10", "is_hidden": True},
                            {"stdin": "5\n-1 -2 -3 -4 -5\n2\n0", "stdout": "-1 -2 0 -3 -4 -5", "is_hidden": True},
                            {"stdin": "4\n100 200 300 400\n1\n150", "stdout": "100 150 200 300 400", "is_hidden": True},
                            {"stdin": "2\n7 9\n2\n11", "stdout": "7 9 11", "is_hidden": True},
                        ]
                    }
                },
                {
                    "title": "Deletion from an Array",
                    "slug": "delete-at-position",
                    "content_type": "VISUALIZATION",
                    "order_index": 5,
                    "estimated_minutes": 15,
                    "recommended_prerequisites": [],
                    "content_json": {
                        "algorithm_name": "deleteElement",
                        "description": "Deleting an element from an array requires shifting all subsequent elements one position to the left, overwriting the target element.",
                        "default_input": {"array": [10, 20, 30, 40, 50], "index": 2},
                        "code_snippet": "def delete(arr, index):\n    for i in range(index, len(arr) - 1):\n        arr[i] = arr[i + 1]\n    arr.pop()\n    return arr",
                        "code_snippets": {
                            "python": "def delete(arr, index):\n    for i in range(index, len(arr) - 1):\n        arr[i] = arr[i + 1]\n    arr.pop()\n    return arr",
                            "java": "public int[] delete(int[] arr, int index) {\n    int[] res = new int[arr.length - 1];\n    for (int i = 0; i < index; i++) res[i] = arr[i];\n    for (int i = index; i < arr.length - 1; i++) res[i] = arr[i + 1];\n    return res;\n}",
                            "cpp": "vector<int> deleteElement(vector<int> arr, int index) {\n    arr.erase(arr.begin() + index);\n    return arr;\n}"
                        },
                        "line_maps": {
                            "python": {"2": 2, "3": 3, "4": 4, "5": 5},
                            "java": {"2": 2, "3": 3, "4": 4, "5": 5},
                            "cpp": {"2": 2, "3": 3, "4": 4, "5": 5}
                        },
                        "complexity": {"time": "O(n)", "space": "O(1)"}
                    },
                    "problem": {
                        "title": "Delete at Position",
                        "function_name": "delete_at_position",
                        "difficulty": "EASY",
                        "description": (
                            "Given an integer array `arr` and a 0-based index `pos`, remove the element at index `pos` "
                            "by shifting all subsequent elements left. Return the modified array.\n\n"
                            "### Constraints:\n"
                            "- `1 <= arr.length <= 1000`\n"
                            "- `0 <= pos < arr.length`\n"
                            "- `-10^5 <= arr[i] <= 10^5`"
                        ),
                        "starter_code_python": (
                            "def delete_at_position(arr: list[int], pos: int) -> list[int]:\n"
                            "    # Write your solution below\n"
                            "    pass\n\n"
                            "if __name__ == '__main__':\n"
                            "    import sys\n"
                            "    lines = sys.stdin.read().split()\n"
                            "    if lines:\n"
                            "        n = int(lines[0])\n"
                            "        arr = [int(x) for x in lines[1:n+1]]\n"
                            "        pos = int(lines[n+1])\n"
                            "        res = delete_at_position(arr, pos)\n"
                            "        print(*(res))\n"
                        ),
                        "starter_code_java": (
                            "import java.util.Scanner;\n\n"
                            "public class Main {\n"
                            "    public static int[] deleteAtPosition(int[] arr, int pos) {\n"
                            "        // Write your solution below\n"
                            "        return arr;\n"
                            "    }\n\n"
                            "    public static void main(String[] args) {\n"
                            "        Scanner sc = new Scanner(System.in);\n"
                            "        if (!sc.hasNextInt()) return;\n"
                            "        int n = sc.nextInt();\n"
                            "        int[] arr = new int[n];\n"
                            "        for (int i = 0; i < n; i++) arr[i] = sc.nextInt();\n"
                            "        int pos = sc.nextInt();\n"
                            "        int[] res = deleteAtPosition(arr, pos);\n"
                            "        for (int i = 0; i < res.length; i++) {\n"
                            "            System.out.print(res[i] + (i < res.length - 1 ? \" \" : \"\"));\n"
                            "        }\n"
                            "        System.out.println();\n"
                            "    }\n"
                            "}\n"
                        ),
                        "starter_code_cpp": (
                            "#include <iostream>\n"
                            "#include <vector>\n"
                            "using namespace std;\n\n"
                            "vector<int> deleteAtPosition(vector<int> arr, int pos) {\n"
                            "    // Write your solution below\n"
                            "    return arr;\n"
                            "}\n\n"
                            "int main() {\n"
                            "    int n;\n"
                            "    if (cin >> n) {\n"
                            "        vector<int> arr(n);\n"
                            "        for (int i = 0; i < n; ++i) cin >> arr[i];\n"
                            "        int pos;\n"
                            "        cin >> pos;\n"
                            "        vector<int> res = deleteAtPosition(arr, pos);\n"
                            "        for (int i = 0; i < (int)res.size(); ++i) {\n"
                            "            cout << res[i] << (i < (int)res.size() - 1 ? \" \" : \"\");\n"
                            "        }\n"
                            "        cout << \"\\n\";\n"
                            "    }\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                        "solution_code_python": (
                            "def delete_at_position(arr: list[int], pos: int) -> list[int]:\n"
                            "    arr.pop(pos)\n"
                            "    return arr\n\n"
                            "if __name__ == '__main__':\n"
                            "    import sys\n"
                            "    lines = sys.stdin.read().split()\n"
                            "    if lines:\n"
                            "        n = int(lines[0])\n"
                            "        arr = [int(x) for x in lines[1:n+1]]\n"
                            "        pos = int(lines[n+1])\n"
                            "        res = delete_at_position(arr, pos)\n"
                            "        print(*(res))\n"
                        ),
                        "solution_code_java": (
                            "import java.util.Scanner;\n\n"
                            "public class Main {\n"
                            "    public static int[] deleteAtPosition(int[] arr, int pos) {\n"
                            "        int[] res = new int[arr.length - 1];\n"
                            "        for (int i = 0; i < pos; i++) res[i] = arr[i];\n"
                            "        for (int i = pos; i < arr.length - 1; i++) res[i] = arr[i + 1];\n"
                            "        return res;\n"
                            "    }\n\n"
                            "    public static void main(String[] args) {\n"
                            "        Scanner sc = new Scanner(System.in);\n"
                            "        if (!sc.hasNextInt()) return;\n"
                            "        int n = sc.nextInt();\n"
                            "        int[] arr = new int[n];\n"
                            "        for (int i = 0; i < n; i++) arr[i] = sc.nextInt();\n"
                            "        int pos = sc.nextInt();\n"
                            "        int[] res = deleteAtPosition(arr, pos);\n"
                            "        for (int i = 0; i < res.length; i++) {\n"
                            "            System.out.print(res[i] + (i < res.length - 1 ? \" \" : \"\"));\n"
                            "        }\n"
                            "        System.out.println();\n"
                            "    }\n"
                            "}\n"
                        ),
                        "solution_code_cpp": (
                            "#include <iostream>\n"
                            "#include <vector>\n"
                            "using namespace std;\n\n"
                            "vector<int> deleteAtPosition(vector<int> arr, int pos) {\n"
                            "    arr.erase(arr.begin() + pos);\n"
                            "    return arr;\n"
                            "}\n\n"
                            "int main() {\n"
                            "    int n;\n"
                            "    if (cin >> n) {\n"
                            "        vector<int> arr(n);\n"
                            "        for (int i = 0; i < n; ++i) cin >> arr[i];\n"
                            "        int pos;\n"
                            "        cin >> pos;\n"
                            "        vector<int> res = deleteAtPosition(arr, pos);\n"
                            "        for (int i = 0; i < (int)res.size(); ++i) {\n"
                            "            cout << res[i] << (i < (int)res.size() - 1 ? \" \" : \"\");\n"
                            "        }\n"
                            "        cout << \"\\n\";\n"
                            "    }\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                        "test_cases": [
                            {"stdin": "5\n10 20 30 40 50\n2", "stdout": "10 20 40 50", "is_hidden": False, "explanation": "Element 30 at index 2 is removed, shifting 40 and 50 left."},
                            {"stdin": "3\n1 2 3\n0", "stdout": "2 3", "is_hidden": False, "explanation": "Deleting index 0 removes head element."},
                            {"stdin": "4\n5 6 7 8\n3", "stdout": "5 6 7", "is_hidden": False, "explanation": "Deleting last element requires 0 shifts."},
                            {"stdin": "2\n100 200\n1", "stdout": "100", "is_hidden": True},
                            {"stdin": "2\n100 200\n0", "stdout": "200", "is_hidden": True},
                            {"stdin": "5\n-1 -2 -3 -4 -5\n3", "stdout": "-1 -2 -3 -5", "is_hidden": True},
                            {"stdin": "4\n7 7 7 7\n1", "stdout": "7 7 7", "is_hidden": True},
                            {"stdin": "6\n1 3 5 7 9 11\n4", "stdout": "1 3 5 7 11", "is_hidden": True},
                        ]
                    }
                },
                {
                    "title": "Updating Array Elements",
                    "slug": "updating-elements",
                    "content_type": "CONCEPT",
                    "order_index": 6,
                    "estimated_minutes": 10,
                    "recommended_prerequisites": [],
                    "content_json": {
                        "overview": "Updating an element directly overwrites the slot at a target index without changing array length. Because the address is calculated in O(1) time using index arithmetic, updates execute in constant O(1) time.",
                        "real_world_analogy": "Replacing an old book with a new book inside locker #3 takes zero shifting of neighboring lockers.",
                        "key_points": [
                            "In-place memory update takes O(1) time and O(1) auxiliary space.",
                            "No adjacent elements need to be shifted.",
                            "Index bounds must be verified before modifying memory."
                        ],
                        "code_example": "arr = [10, 20, 30, 40]\narr[2] = 99  # Overwrites index 2 in O(1) time -> [10, 20, 99, 40]",
                        "complexity": {"time": "O(1)", "space": "O(1)"}
                    }
                },
            ],
        },

        # ======================================================================
        # LEVEL 2: Array Problem Solving
        # ======================================================================
        {
            "title": "Level 2: Array Problem Solving",
            "order_index": 2,
            "level": 2,
            "level_title": "Array Problem Solving",
            "recommended_prerequisites": [],
            "lessons": [
                {
                    "title": "Finding Maximum and Minimum",
                    "slug": "finding-maximum-and-minimum",
                    "content_type": "VISUALIZATION",
                    "order_index": 1,
                    "estimated_minutes": 12,
                    "recommended_prerequisites": [],
                    "content_json": {
                        "algorithm_name": "findMaximum",
                        "description": "Scan through the array maintaining the best extremum seen so far, updating when a larger or smaller element is encountered.",
                        "default_input": {"array": [3, 7, 2, 9, 5]},
                        "code_snippet": "def find_max(arr):\n    max_val = arr[0]\n    for i in range(1, len(arr)):\n        if arr[i] > max_val:\n            max_val = arr[i]\n    return max_val",
                        "complexity": {"time": "O(n)", "space": "O(1)"}
                    }
                },
                {
                    "title": "Reversing an Array",
                    "slug": "reverse-array",
                    "content_type": "VISUALIZATION",
                    "order_index": 2,
                    "estimated_minutes": 12,
                    "recommended_prerequisites": [],
                    "content_json": {
                        "algorithm_name": "reverseArray",
                        "description": "Two pointers left at index 0 and right at index n-1 swap elements and move towards the center until they meet.",
                        "default_input": {"array": [1, 2, 3, 4, 5]},
                        "code_snippet": "def reverse(arr):\n    left, right = 0, len(arr) - 1\n    while left < right:\n        arr[left], arr[right] = arr[right], arr[left]\n        left += 1\n        right -= 1\n    return arr",
                        "complexity": {"time": "O(n)", "space": "O(1)"}
                    }
                },
                {
                    "title": "Linear Search",
                    "slug": "linear-search",
                    "content_type": "VISUALIZATION",
                    "order_index": 3,
                    "estimated_minutes": 10,
                    "recommended_prerequisites": [],
                    "content_json": {
                        "algorithm_name": "linearSearch",
                        "description": "Sequentially examine every element until the target value is found or the end of the array is reached.",
                        "default_input": {"array": [4, 2, 7, 1, 9], "target": 7},
                        "code_snippet": "def linear_search(arr, target):\n    for i in range(len(arr)):\n        if arr[i] == target:\n            return i\n    return -1",
                        "complexity": {"time": "O(n)", "space": "O(1)"}
                    }
                },
                {
                    "title": "Two Sum",
                    "slug": "two-sum",
                    "content_type": "VISUALIZATION",
                    "order_index": 4,
                    "estimated_minutes": 18,
                    "recommended_prerequisites": [],
                    "content_json": {
                        "algorithm_name": "twoSum",
                        "description": "Scan through the array to find two elements whose sum equals target. Can be visualized with brute force or complement hashing.",
                        "default_input": {"array": [2, 7, 11, 15], "target": 9},
                        "code_snippet": "def two_sum(arr, target):\n    for i in range(len(arr)):\n        for j in range(i + 1, len(arr)):\n            if arr[i] + arr[j] == target:\n                return [i, j]\n    return []",
                        "complexity": {"time": "O(n^2) brute / O(n) hash map", "space": "O(1) / O(n)"}
                    },
                    "problem": {
                        "title": "Two Sum",
                        "function_name": "two_sum",
                        "difficulty": "EASY",
                        "description": (
                            "Given an array of integers `nums` and an integer `target`, return indices of the two numbers "
                            "such that they add up to `target` (smaller index first).\n\n"
                            "You may assume each input has exactly one solution, and you may not use the same element twice.\n\n"
                            "### Constraints:\n"
                            "- `2 <= nums.length <= 10^4`\n"
                            "- `-10^9 <= nums[i] <= 10^9`\n"
                            "- `-10^9 <= target <= 10^9`"
                        ),
                        "starter_code_python": (
                            "def two_sum(nums: list[int], target: int) -> list[int]:\n"
                            "    # Write your solution below\n"
                            "    return []\n\n"
                            "if __name__ == '__main__':\n"
                            "    import sys\n"
                            "    lines = sys.stdin.read().split()\n"
                            "    if lines:\n"
                            "        n = int(lines[0])\n"
                            "        nums = [int(x) for x in lines[1:n+1]]\n"
                            "        target = int(lines[n+1])\n"
                            "        res = two_sum(nums, target)\n"
                            "        print(*(res))\n"
                        ),
                        "starter_code_java": (
                            "import java.util.Scanner;\n\n"
                            "public class Main {\n"
                            "    public static int[] twoSum(int[] nums, int target) {\n"
                            "        // Write your solution below\n"
                            "        return new int[]{};\n"
                            "    }\n\n"
                            "    public static void main(String[] args) {\n"
                            "        Scanner sc = new Scanner(System.in);\n"
                            "        if (!sc.hasNextInt()) return;\n"
                            "        int n = sc.nextInt();\n"
                            "        int[] nums = new int[n];\n"
                            "        for (int i = 0; i < n; i++) nums[i] = sc.nextInt();\n"
                            "        int target = sc.nextInt();\n"
                            "        int[] res = twoSum(nums, target);\n"
                            "        System.out.println(res[0] + \" \" + res[1]);\n"
                            "    }\n"
                            "}\n"
                        ),
                        "starter_code_cpp": (
                            "#include <iostream>\n"
                            "#include <vector>\n"
                            "using namespace std;\n\n"
                            "vector<int> twoSum(vector<int>& nums, int target) {\n"
                            "    // Write your solution below\n"
                            "    return {};\n"
                            "}\n\n"
                            "int main() {\n"
                            "    int n;\n"
                            "    if (cin >> n) {\n"
                            "        vector<int> nums(n);\n"
                            "        for (int i = 0; i < n; ++i) cin >> nums[i];\n"
                            "        int target;\n"
                            "        cin >> target;\n"
                            "        vector<int> res = twoSum(nums, target);\n"
                            "        cout << res[0] << \" \" << res[1] << \"\\n\";\n"
                            "    }\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                        "solution_code_python": (
                            "def two_sum(nums: list[int], target: int) -> list[int]:\n"
                            "    seen = {}\n"
                            "    for i, x in enumerate(nums):\n"
                            "        complement = target - x\n"
                            "        if complement in seen:\n"
                            "            return [seen[complement], i]\n"
                            "        seen[x] = i\n"
                            "    return []\n\n"
                            "if __name__ == '__main__':\n"
                            "    import sys\n"
                            "    lines = sys.stdin.read().split()\n"
                            "    if lines:\n"
                            "        n = int(lines[0])\n"
                            "        nums = [int(x) for x in lines[1:n+1]]\n"
                            "        target = int(lines[n+1])\n"
                            "        res = two_sum(nums, target)\n"
                            "        print(*(res))\n"
                        ),
                        "solution_code_java": (
                            "import java.util.HashMap;\n"
                            "import java.util.Map;\n"
                            "import java.util.Scanner;\n\n"
                            "public class Main {\n"
                            "    public static int[] twoSum(int[] nums, int target) {\n"
                            "        Map<Integer, Integer> map = new HashMap<>();\n"
                            "        for (int i = 0; i < nums.length; i++) {\n"
                            "            int complement = target - nums[i];\n"
                            "            if (map.containsKey(complement)) {\n"
                            "                return new int[]{map.get(complement), i};\n"
                            "            }\n"
                            "            map.put(nums[i], i);\n"
                            "        }\n"
                            "        return new int[]{};\n"
                            "    }\n\n"
                            "    public static void main(String[] args) {\n"
                            "        Scanner sc = new Scanner(System.in);\n"
                            "        if (!sc.hasNextInt()) return;\n"
                            "        int n = sc.nextInt();\n"
                            "        int[] nums = new int[n];\n"
                            "        for (int i = 0; i < n; i++) nums[i] = sc.nextInt();\n"
                            "        int target = sc.nextInt();\n"
                            "        int[] res = twoSum(nums, target);\n"
                            "        System.out.println(res[0] + \" \" + res[1]);\n"
                            "    }\n"
                            "}\n"
                        ),
                        "solution_code_cpp": (
                            "#include <iostream>\n"
                            "#include <vector>\n"
                            "#include <unordered_map>\n"
                            "using namespace std;\n\n"
                            "vector<int> twoSum(vector<int>& nums, int target) {\n"
                            "    unordered_map<int, int> seen;\n"
                            "    for (int i = 0; i < (int)nums.size(); ++i) {\n"
                            "        int comp = target - nums[i];\n"
                            "        if (seen.count(comp)) return {seen[comp], i};\n"
                            "        seen[nums[i]] = i;\n"
                            "    }\n"
                            "    return {};\n"
                            "}\n\n"
                            "int main() {\n"
                            "    int n;\n"
                            "    if (cin >> n) {\n"
                            "        vector<int> nums(n);\n"
                            "        for (int i = 0; i < n; ++i) cin >> nums[i];\n"
                            "        int target;\n"
                            "        cin >> target;\n"
                            "        vector<int> res = twoSum(nums, target);\n"
                            "        cout << res[0] << \" \" << res[1] << \"\\n\";\n"
                            "    }\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                        "test_cases": [
                            {"stdin": "4\n2 7 11 15\n9", "stdout": "0 1", "is_hidden": False, "explanation": "nums[0] + nums[1] == 2 + 7 == 9."},
                            {"stdin": "3\n3 2 4\n6", "stdout": "1 2", "is_hidden": False, "explanation": "nums[1] + nums[2] == 2 + 4 == 6."},
                            {"stdin": "2\n3 3\n6", "stdout": "0 1", "is_hidden": False, "explanation": "nums[0] + nums[1] == 3 + 3 == 6."},
                            {"stdin": "5\n1 5 3 7 9\n12", "stdout": "1 3", "is_hidden": True},
                            {"stdin": "4\n-1 -2 -3 -4\n-6", "stdout": "1 3", "is_hidden": True},
                            {"stdin": "4\n0 4 3 0\n0", "stdout": "0 3", "is_hidden": True},
                            {"stdin": "3\n-3 4 3\n0", "stdout": "0 2", "is_hidden": True},
                            {"stdin": "5\n100 200 500 800 1000\n1300", "stdout": "2 3", "is_hidden": True},
                        ]
                    }
                },
                {
                    "title": "Contains Duplicate",
                    "slug": "contains-duplicate",
                    "content_type": "PROBLEM",
                    "order_index": 5,
                    "estimated_minutes": 15,
                    "recommended_prerequisites": [],
                    "content_json": {
                        "overview": "Given an integer array nums, return true if any value appears at least twice in the array, and return false if every element is distinct.",
                        "similar_to": "LeetCode #217"
                    },
                    "problem": {
                        "title": "Contains Duplicate",
                        "function_name": "contains_duplicate",
                        "difficulty": "EASY",
                        "description": (
                            "Given an integer array `nums`, return `true` if any value appears at least twice in the array, "
                            "and return `false` if every element is distinct.\n\n"
                            "### Constraints:\n"
                            "- `1 <= nums.length <= 10^5`\n"
                            "- `-10^9 <= nums[i] <= 10^9`"
                        ),
                        "starter_code_python": (
                            "def contains_duplicate(nums: list[int]) -> bool:\n"
                            "    # Write your solution below\n"
                            "    return False\n\n"
                            "if __name__ == '__main__':\n"
                            "    import sys\n"
                            "    lines = sys.stdin.read().split()\n"
                            "    if lines:\n"
                            "        n = int(lines[0])\n"
                            "        nums = [int(x) for x in lines[1:n+1]]\n"
                            "        print(\"true\" if contains_duplicate(nums) else \"false\")\n"
                        ),
                        "starter_code_java": (
                            "import java.util.Scanner;\n\n"
                            "public class Main {\n"
                            "    public static boolean containsDuplicate(int[] nums) {\n"
                            "        // Write your solution below\n"
                            "        return false;\n"
                            "    }\n\n"
                            "    public static void main(String[] args) {\n"
                            "        Scanner sc = new Scanner(System.in);\n"
                            "        if (!sc.hasNextInt()) return;\n"
                            "        int n = sc.nextInt();\n"
                            "        int[] nums = new int[n];\n"
                            "        for (int i = 0; i < n; i++) nums[i] = sc.nextInt();\n"
                            "        System.out.println(containsDuplicate(nums) ? \"true\" : \"false\");\n"
                            "    }\n"
                            "}\n"
                        ),
                        "starter_code_cpp": (
                            "#include <iostream>\n"
                            "#include <vector>\n"
                            "using namespace std;\n\n"
                            "bool containsDuplicate(vector<int>& nums) {\n"
                            "    // Write your solution below\n"
                            "    return false;\n"
                            "}\n\n"
                            "int main() {\n"
                            "    int n;\n"
                            "    if (cin >> n) {\n"
                            "        vector<int> nums(n);\n"
                            "        for (int i = 0; i < n; ++i) cin >> nums[i];\n"
                            "        cout << (containsDuplicate(nums) ? \"true\" : \"false\") << \"\\n\";\n"
                            "    }\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                        "solution_code_python": (
                            "def contains_duplicate(nums: list[int]) -> bool:\n"
                            "    return len(nums) != len(set(nums))\n\n"
                            "if __name__ == '__main__':\n"
                            "    import sys\n"
                            "    lines = sys.stdin.read().split()\n"
                            "    if lines:\n"
                            "        n = int(lines[0])\n"
                            "        nums = [int(x) for x in lines[1:n+1]]\n"
                            "        print(\"true\" if contains_duplicate(nums) else \"false\")\n"
                        ),
                        "solution_code_java": (
                            "import java.util.HashSet;\n"
                            "import java.util.Scanner;\n"
                            "import java.util.Set;\n\n"
                            "public class Main {\n"
                            "    public static boolean containsDuplicate(int[] nums) {\n"
                            "        Set<Integer> set = new HashSet<>();\n"
                            "        for (int x : nums) {\n"
                            "            if (!set.add(x)) return true;\n"
                            "        }\n"
                            "        return false;\n"
                            "    }\n\n"
                            "    public static void main(String[] args) {\n"
                            "        Scanner sc = new Scanner(System.in);\n"
                            "        if (!sc.hasNextInt()) return;\n"
                            "        int n = sc.nextInt();\n"
                            "        int[] nums = new int[n];\n"
                            "        for (int i = 0; i < n; i++) nums[i] = sc.nextInt();\n"
                            "        System.out.println(containsDuplicate(nums) ? \"true\" : \"false\");\n"
                            "    }\n"
                            "}\n"
                        ),
                        "solution_code_cpp": (
                            "#include <iostream>\n"
                            "#include <vector>\n"
                            "#include <unordered_set>\n"
                            "using namespace std;\n\n"
                            "bool containsDuplicate(vector<int>& nums) {\n"
                            "    unordered_set<int> set;\n"
                            "    for (int x : nums) {\n"
                            "        if (set.count(x)) return true;\n"
                            "        set.insert(x);\n"
                            "    }\n"
                            "    return false;\n"
                            "}\n\n"
                            "int main() {\n"
                            "    int n;\n"
                            "    if (cin >> n) {\n"
                            "        vector<int> nums(n);\n"
                            "        for (int i = 0; i < n; ++i) cin >> nums[i];\n"
                            "        cout << (containsDuplicate(nums) ? \"true\" : \"false\") << \"\\n\";\n"
                            "    }\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                        "test_cases": [
                            {"stdin": "4\n1 2 3 1", "stdout": "true", "is_hidden": False, "explanation": "1 appears twice at indices 0 and 3."},
                            {"stdin": "4\n1 2 3 4", "stdout": "false", "is_hidden": False, "explanation": "All elements are distinct."},
                            {"stdin": "10\n1 1 1 3 3 4 3 2 4 2", "stdout": "true", "is_hidden": False, "explanation": "Multiple duplicates exist."},
                            {"stdin": "1\n42", "stdout": "false", "is_hidden": True},
                            {"stdin": "2\n9 9", "stdout": "true", "is_hidden": True},
                            {"stdin": "3\n-5 0 5", "stdout": "false", "is_hidden": True},
                            {"stdin": "4\n-10 -10 20 30", "stdout": "true", "is_hidden": True},
                            {"stdin": "6\n10 20 30 40 50 60", "stdout": "false", "is_hidden": True},
                        ]
                    }
                },
                {
                    "title": "Prefix Sum Technique",
                    "slug": "prefix-sum-technique",
                    "content_type": "VISUALIZATION",
                    "order_index": 6,
                    "estimated_minutes": 18,
                    "recommended_prerequisites": ["array-traversal"],
                    "content_json": {
                        "algorithm_name": "prefixSum",
                        "description": "Precompute cumulative prefix sums prefix[i] = prefix[i-1] + arr[i-1] so any range sum query sum(L..R) can be answered in O(1) time.",
                        "default_input": {"array": [2, 4, 1, 7, 3]},
                        "code_snippet": "def build_prefix_sum(arr):\n    prefix = [0] * (len(arr) + 1)\n    for i in range(len(arr)):\n        prefix[i + 1] = prefix[i] + arr[i]\n    return prefix",
                        "code_snippets": {
                            "python": "def build_prefix_sum(arr):\n    prefix = [0] * (len(arr) + 1)\n    for i in range(len(arr)):\n        prefix[i + 1] = prefix[i] + arr[i]\n    return prefix",
                            "java": "public int[] buildPrefixSum(int[] arr) {\n    int[] prefix = new int[arr.length + 1];\n    for (int i = 0; i < arr.length; i++) {\n        prefix[i + 1] = prefix[i] + arr[i];\n    }\n    return prefix;\n}",
                            "cpp": "vector<int> buildPrefixSum(const vector<int>& arr) {\n    vector<int> prefix(arr.size() + 1, 0);\n    for (size_t i = 0; i < arr.size(); ++i) {\n        prefix[i + 1] = prefix[i] + arr[i];\n    }\n    return prefix;\n}"
                        },
                        "line_maps": {
                            "python": {"2": 2, "3": 3, "4": 4, "5": 5},
                            "java": {"2": 2, "3": 3, "4": 4, "5": 5},
                            "cpp": {"2": 2, "3": 3, "4": 4, "5": 5}
                        },
                        "complexity": {"time": "Precompute O(n), Query O(1)", "space": "O(n)"}
                    },
                    "problem": {
                        "title": "Range Sum Queries",
                        "function_name": "range_sum_queries",
                        "difficulty": "MEDIUM",
                        "description": (
                            "Given an array `arr` and `q` range queries, where each query contains `left` and `right` "
                            "(0-based inclusive), return the sum of elements between `left` and `right`.\n\n"
                            "### Constraints:\n"
                            "- `1 <= arr.length <= 10^5`\n"
                            "- `1 <= q <= 10^4`\n"
                            "- `0 <= left <= right < arr.length`\n"
                            "- `-10^4 <= arr[i] <= 10^4`"
                        ),
                        "starter_code_python": (
                            "def range_sum_queries(arr: list[int], queries: list[tuple[int, int]]) -> list[int]:\n"
                            "    # Write your solution below using prefix sums\n"
                            "    return []\n\n"
                            "if __name__ == '__main__':\n"
                            "    import sys\n"
                            "    lines = sys.stdin.read().split()\n"
                            "    if lines:\n"
                            "        n = int(lines[0])\n"
                            "        arr = [int(x) for x in lines[1:n+1]]\n"
                            "        q = int(lines[n+1])\n"
                            "        idx = n + 2\n"
                            "        queries = []\n"
                            "        for _ in range(q):\n"
                            "            queries.append((int(lines[idx]), int(lines[idx+1])))\n"
                            "            idx += 2\n"
                            "        for ans in range_sum_queries(arr, queries):\n"
                            "            print(ans)\n"
                        ),
                        "starter_code_java": (
                            "import java.util.Scanner;\n\n"
                            "public class Main {\n"
                            "    public static int[] rangeSumQueries(int[] arr, int[][] queries) {\n"
                            "        // Write your solution below\n"
                            "        return new int[queries.length];\n"
                            "    }\n\n"
                            "    public static void main(String[] args) {\n"
                            "        Scanner sc = new Scanner(System.in);\n"
                            "        if (!sc.hasNextInt()) return;\n"
                            "        int n = sc.nextInt();\n"
                            "        int[] arr = new int[n];\n"
                            "        for (int i = 0; i < n; i++) arr[i] = sc.nextInt();\n"
                            "        int q = sc.nextInt();\n"
                            "        int[][] queries = new int[q][2];\n"
                            "        for (int i = 0; i < q; i++) {\n"
                            "            queries[i][0] = sc.nextInt();\n"
                            "            queries[i][1] = sc.nextInt();\n"
                            "        }\n"
                            "        int[] res = rangeSumQueries(arr, queries);\n"
                            "        for (int ans : res) System.out.println(ans);\n"
                            "    }\n"
                            "}\n"
                        ),
                        "starter_code_cpp": (
                            "#include <iostream>\n"
                            "#include <vector>\n"
                            "using namespace std;\n\n"
                            "vector<long long> rangeSumQueries(const vector<int>& arr, const vector<pair<int, int>>& queries) {\n"
                            "    // Write your solution below\n"
                            "    return {};\n"
                            "}\n\n"
                            "int main() {\n"
                            "    int n;\n"
                            "    if (cin >> n) {\n"
                            "        vector<int> arr(n);\n"
                            "        for (int i = 0; i < n; ++i) cin >> arr[i];\n"
                            "        int q;\n"
                            "        cin >> q;\n"
                            "        vector<pair<int, int>> queries(q);\n"
                            "        for (int i = 0; i < q; ++i) cin >> queries[i].first >> queries[i].second;\n"
                            "        for (long long ans : rangeSumQueries(arr, queries)) cout << ans << \"\\n\";\n"
                            "    }\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                        "solution_code_python": (
                            "def range_sum_queries(arr: list[int], queries: list[tuple[int, int]]) -> list[int]:\n"
                            "    prefix = [0] * (len(arr) + 1)\n"
                            "    for i in range(len(arr)):\n"
                            "        prefix[i + 1] = prefix[i] + arr[i]\n"
                            "    res = []\n"
                            "    for l, r in queries:\n"
                            "        res.append(prefix[r + 1] - prefix[l])\n"
                            "    return res\n\n"
                            "if __name__ == '__main__':\n"
                            "    import sys\n"
                            "    lines = sys.stdin.read().split()\n"
                            "    if lines:\n"
                            "        n = int(lines[0])\n"
                            "        arr = [int(x) for x in lines[1:n+1]]\n"
                            "        q = int(lines[n+1])\n"
                            "        idx = n + 2\n"
                            "        queries = []\n"
                            "        for _ in range(q):\n"
                            "            queries.append((int(lines[idx]), int(lines[idx+1])))\n"
                            "            idx += 2\n"
                            "        for ans in range_sum_queries(arr, queries):\n"
                            "            print(ans)\n"
                        ),
                        "solution_code_java": (
                            "import java.util.Scanner;\n\n"
                            "public class Main {\n"
                            "    public static long[] rangeSumQueries(int[] arr, int[][] queries) {\n"
                            "        long[] prefix = new long[arr.length + 1];\n"
                            "        for (int i = 0; i < arr.length; i++) {\n"
                            "            prefix[i + 1] = prefix[i] + arr[i];\n"
                            "        }\n"
                            "        long[] res = new long[queries.length];\n"
                            "        for (int i = 0; i < queries.length; i++) {\n"
                            "            int l = queries[i][0];\n"
                            "            int r = queries[i][1];\n"
                            "            res[i] = prefix[r + 1] - prefix[l];\n"
                            "        }\n"
                            "        return res;\n"
                            "    }\n\n"
                            "    public static void main(String[] args) {\n"
                            "        Scanner sc = new Scanner(System.in);\n"
                            "        if (!sc.hasNextInt()) return;\n"
                            "        int n = sc.nextInt();\n"
                            "        int[] arr = new int[n];\n"
                            "        for (int i = 0; i < n; i++) arr[i] = sc.nextInt();\n"
                            "        int q = sc.nextInt();\n"
                            "        int[][] queries = new int[q][2];\n"
                            "        for (int i = 0; i < q; i++) {\n"
                            "            queries[i][0] = sc.nextInt();\n"
                            "            queries[i][1] = sc.nextInt();\n"
                            "        }\n"
                            "        long[] res = rangeSumQueries(arr, queries);\n"
                            "        for (long ans : res) System.out.println(ans);\n"
                            "    }\n"
                            "}\n"
                        ),
                        "solution_code_cpp": (
                            "#include <iostream>\n"
                            "#include <vector>\n"
                            "using namespace std;\n\n"
                            "vector<long long> rangeSumQueries(const vector<int>& arr, const vector<pair<int, int>>& queries) {\n"
                            "    vector<long long> prefix(arr.size() + 1, 0);\n"
                            "    for (size_t i = 0; i < arr.size(); ++i) {\n"
                            "        prefix[i + 1] = prefix[i] + arr[i];\n"
                            "    }\n"
                            "    vector<long long> res;\n"
                            "    res.reserve(queries.size());\n"
                            "    for (auto& q : queries) {\n"
                            "        res.push_back(prefix[q.second + 1] - prefix[q.first]);\n"
                            "    }\n"
                            "    return res;\n"
                            "}\n\n"
                            "int main() {\n"
                            "    int n;\n"
                            "    if (cin >> n) {\n"
                            "        vector<int> arr(n);\n"
                            "        for (int i = 0; i < n; ++i) cin >> arr[i];\n"
                            "        int q;\n"
                            "        cin >> q;\n"
                            "        vector<pair<int, int>> queries(q);\n"
                            "        for (int i = 0; i < q; ++i) cin >> queries[i].first >> queries[i].second;\n"
                            "        for (long long ans : rangeSumQueries(arr, queries)) cout << ans << \"\\n\";\n"
                            "    }\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                        "test_cases": [
                            {"stdin": "5\n2 4 1 7 3\n2\n0 2\n1 3", "stdout": "7\n12", "is_hidden": False, "explanation": "2+4+1=7; 4+1+7=12."},
                            {"stdin": "3\n1 2 3\n1\n0 2", "stdout": "6", "is_hidden": False, "explanation": "Total sum 1+2+3=6."},
                            {"stdin": "4\n-2 0 3 -5\n2\n0 3\n1 2", "stdout": "-4\n3", "is_hidden": False, "explanation": "-2+0+3-5=-4; 0+3=3."},
                            {"stdin": "1\n10\n1\n0 0", "stdout": "10", "is_hidden": True},
                            {"stdin": "5\n5 5 5 5 5\n2\n1 3\n0 4", "stdout": "15\n25", "is_hidden": True},
                            {"stdin": "4\n1 -1 1 -1\n3\n0 1\n1 2\n0 3", "stdout": "0\n0\n0", "is_hidden": True},
                            {"stdin": "6\n10 20 30 40 50 60\n3\n0 1\n2 4\n0 5", "stdout": "30\n120\n210", "is_hidden": True},
                            {"stdin": "3\n-100 -200 -300\n1\n0 2", "stdout": "-600", "is_hidden": True},
                        ]
                    }
                },
            ],
        },

        # ======================================================================
        # LEVEL 3: Advanced Array Techniques
        # ======================================================================
        {
            "title": "Level 3: Advanced Array Techniques",
            "order_index": 3,
            "level": 3,
            "level_title": "Advanced Array Techniques",
            "recommended_prerequisites": [],
            "lessons": [
                {
                    "title": "Two Pointer Technique",
                    "slug": "two-pointer-technique",
                    "content_type": "CONCEPT",
                    "order_index": 1,
                    "estimated_minutes": 15,
                    "recommended_prerequisites": [],
                    "content_json": {
                        "overview": "The two-pointer technique uses two moving index markers to traverse an array, often from opposite ends or at different speeds, avoiding quadratic nested loops and solving problems in linear O(n) time.",
                        "real_world_analogy": "Two people walking towards each other from opposite ends of a bridge meet at the middle in half the time.",
                        "key_points": [
                            "Opposite-end pointers (left, right) are ideal for sorted arrays, palindromes, and container problems.",
                            "Fast and slow pointers (tortoise and hare) excel at duplicate removal, cycles, and partitions.",
                            "Drastically reduces time complexity from O(n^2) to O(n)."
                        ],
                        "code_example": "left, right = 0, len(nums) - 1\nwhile left < right:\n    if nums[left] + nums[right] == target: break\n    elif nums[left] + nums[right] < target: left += 1\n    else: right -= 1",
                        "complexity": {"time": "O(n)", "space": "O(1)"}
                    }
                },
                {
                    "title": "Sliding Window Technique",
                    "slug": "sliding-window-technique",
                    "content_type": "VISUALIZATION",
                    "order_index": 2,
                    "estimated_minutes": 18,
                    "recommended_prerequisites": ["two-pointer-technique"],
                    "content_json": {
                        "algorithm_name": "slidingWindow",
                        "description": "Maintain a running window [L..R] over contiguous elements. As R expands, add incoming elements; as L shrinks, subtract outgoing elements, keeping operations O(1) per step.",
                        "default_input": {"array": [2, 1, 5, 1, 3, 2], "k": 3},
                        "code_snippet": "def max_sub_array_of_size_k(k, arr):\n    max_sum, window_sum = 0, sum(arr[:k])\n    max_sum = window_sum\n    for i in range(len(arr) - k):\n        window_sum = window_sum - arr[i] + arr[i + k]\n        max_sum = max(max_sum, window_sum)\n    return max_sum",
                        "code_snippets": {
                            "python": "def max_sub_array_of_size_k(k, arr):\n    max_sum, window_sum = 0, sum(arr[:k])\n    max_sum = window_sum\n    for i in range(len(arr) - k):\n        window_sum = window_sum - arr[i] + arr[i + k]\n        max_sum = max(max_sum, window_sum)\n    return max_sum",
                            "java": "public int maxSumSubarray(int[] arr, int k) {\n    int windowSum = 0;\n    for (int i = 0; i < k; i++) windowSum += arr[i];\n    int maxSum = windowSum;\n    for (int i = k; i < arr.length; i++) {\n        windowSum += arr[i] - arr[i - k];\n        maxSum = Math.max(maxSum, windowSum);\n    }\n    return maxSum;\n}",
                            "cpp": "int maxSumSubarray(const vector<int>& arr, int k) {\n    int windowSum = 0;\n    for (int i = 0; i < k; ++i) windowSum += arr[i];\n    int maxSum = windowSum;\n    for (size_t i = k; i < arr.size(); ++i) {\n        windowSum += arr[i] - arr[i - k];\n        maxSum = max(maxSum, windowSum);\n    }\n    return maxSum;\n}"
                        },
                        "line_maps": {
                            "python": {"2": 2, "3": 3, "4": 4, "5": 5, "6": 6},
                            "java": {"2": 2, "3": 3, "4": 4, "5": 5, "6": 6},
                            "cpp": {"2": 2, "3": 3, "4": 4, "5": 5, "6": 6}
                        },
                        "complexity": {"time": "O(n)", "space": "O(1)"}
                    },
                    "problem": {
                        "title": "Max Sum Subarray of Size K",
                        "function_name": "max_sum_subarray_of_size_k",
                        "difficulty": "MEDIUM",
                        "description": (
                            "Given an array of integers `nums` and a positive integer `k`, find the maximum sum of any "
                            "contiguous subarray of size `k`.\n\n"
                            "### Constraints:\n"
                            "- `1 <= k <= nums.length <= 10^5`\n"
                            "- `-10^4 <= nums[i] <= 10^4`"
                        ),
                        "starter_code_python": (
                            "def max_sum_subarray_of_size_k(nums: list[int], k: int) -> int:\n"
                            "    # Write your solution below\n"
                            "    return 0\n\n"
                            "if __name__ == '__main__':\n"
                            "    import sys\n"
                            "    lines = sys.stdin.read().split()\n"
                            "    if lines:\n"
                            "        n = int(lines[0])\n"
                            "        nums = [int(x) for x in lines[1:n+1]]\n"
                            "        k = int(lines[n+1])\n"
                            "        print(max_sum_subarray_of_size_k(nums, k))\n"
                        ),
                        "starter_code_java": (
                            "import java.util.Scanner;\n\n"
                            "public class Main {\n"
                            "    public static int maxSumSubarray(int[] nums, int k) {\n"
                            "        // Write your solution below\n"
                            "        return 0;\n"
                            "    }\n\n"
                            "    public static void main(String[] args) {\n"
                            "        Scanner sc = new Scanner(System.in);\n"
                            "        if (!sc.hasNextInt()) return;\n"
                            "        int n = sc.nextInt();\n"
                            "        int[] nums = new int[n];\n"
                            "        for (int i = 0; i < n; i++) nums[i] = sc.nextInt();\n"
                            "        int k = sc.nextInt();\n"
                            "        System.out.println(maxSumSubarray(nums, k));\n"
                            "    }\n"
                            "}\n"
                        ),
                        "starter_code_cpp": (
                            "#include <iostream>\n"
                            "#include <vector>\n"
                            "using namespace std;\n\n"
                            "int maxSumSubarray(const vector<int>& nums, int k) {\n"
                            "    // Write your solution below\n"
                            "    return 0;\n"
                            "}\n\n"
                            "int main() {\n"
                            "    int n;\n"
                            "    if (cin >> n) {\n"
                            "        vector<int> nums(n);\n"
                            "        for (int i = 0; i < n; ++i) cin >> nums[i];\n"
                            "        int k;\n"
                            "        cin >> k;\n"
                            "        cout << maxSumSubarray(nums, k) << \"\\n\";\n"
                            "    }\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                        "solution_code_python": (
                            "def max_sum_subarray_of_size_k(nums: list[int], k: int) -> int:\n"
                            "    cur = sum(nums[:k])\n"
                            "    best = cur\n"
                            "    for i in range(k, len(nums)):\n"
                            "        cur += nums[i] - nums[i - k]\n"
                            "        if cur > best:\n"
                            "            best = cur\n"
                            "    return best\n\n"
                            "if __name__ == '__main__':\n"
                            "    import sys\n"
                            "    lines = sys.stdin.read().split()\n"
                            "    if lines:\n"
                            "        n = int(lines[0])\n"
                            "        nums = [int(x) for x in lines[1:n+1]]\n"
                            "        k = int(lines[n+1])\n"
                            "        print(max_sum_subarray_of_size_k(nums, k))\n"
                        ),
                        "solution_code_java": (
                            "import java.util.Scanner;\n\n"
                            "public class Main {\n"
                            "    public static int maxSumSubarray(int[] nums, int k) {\n"
                            "        int cur = 0;\n"
                            "        for (int i = 0; i < k; i++) cur += nums[i];\n"
                            "        int best = cur;\n"
                            "        for (int i = k; i < nums.length; i++) {\n"
                            "            cur += nums[i] - nums[i - k];\n"
                            "            if (cur > best) best = cur;\n"
                            "        }\n"
                            "        return best;\n"
                            "    }\n\n"
                            "    public static void main(String[] args) {\n"
                            "        Scanner sc = new Scanner(System.in);\n"
                            "        if (!sc.hasNextInt()) return;\n"
                            "        int n = sc.nextInt();\n"
                            "        int[] nums = new int[n];\n"
                            "        for (int i = 0; i < n; i++) nums[i] = sc.nextInt();\n"
                            "        int k = sc.nextInt();\n"
                            "        System.out.println(maxSumSubarray(nums, k));\n"
                            "    }\n"
                            "}\n"
                        ),
                        "solution_code_cpp": (
                            "#include <iostream>\n"
                            "#include <vector>\n"
                            "using namespace std;\n\n"
                            "int maxSumSubarray(const vector<int>& nums, int k) {\n"
                            "    int cur = 0;\n"
                            "    for (int i = 0; i < k; ++i) cur += nums[i];\n"
                            "    int best = cur;\n"
                            "    for (size_t i = k; i < nums.size(); ++i) {\n"
                            "        cur += nums[i] - nums[i - k];\n"
                            "        if (cur > best) best = cur;\n"
                            "    }\n"
                            "    return best;\n"
                            "}\n\n"
                            "int main() {\n"
                            "    int n;\n"
                            "    if (cin >> n) {\n"
                            "        vector<int> nums(n);\n"
                            "        for (int i = 0; i < n; ++i) cin >> nums[i];\n"
                            "        int k;\n"
                            "        cin >> k;\n"
                            "        cout << maxSumSubarray(nums, k) << \"\\n\";\n"
                            "    }\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                        "test_cases": [
                            {"stdin": "6\n2 1 5 1 3 2\n3", "stdout": "9", "is_hidden": False, "explanation": "Subarray [5, 1, 3] yields sum 9."},
                            {"stdin": "4\n2 3 4 1\n2", "stdout": "7", "is_hidden": False, "explanation": "Subarray [3, 4] yields max sum 7."},
                            {"stdin": "3\n1 2 3\n3", "stdout": "6", "is_hidden": False, "explanation": "Subarray of size 3 is the full array, sum 6."},
                            {"stdin": "1\n5\n1", "stdout": "5", "is_hidden": True},
                            {"stdin": "5\n-1 -2 -3 -4 -5\n2", "stdout": "-3", "is_hidden": True},
                            {"stdin": "6\n100 200 100 400 500 100\n3", "stdout": "1000", "is_hidden": True},
                            {"stdin": "4\n0 0 0 0\n2", "stdout": "0", "is_hidden": True},
                            {"stdin": "5\n-10 20 -5 15 -20\n3", "stdout": "30", "is_hidden": True},
                        ]
                    }
                },
                {
                    "title": "Kadane's Algorithm",
                    "slug": "kadane-algorithm",
                    "content_type": "VISUALIZATION",
                    "order_index": 3,
                    "estimated_minutes": 20,
                    "recommended_prerequisites": ["array-traversal"],
                    "content_json": {
                        "algorithm_name": "kadaneMaxSubarray",
                        "description": "Kadane's algorithm computes the maximum contiguous subarray sum in linear O(n) time by dynamically deciding whether to extend the previous subarray or start fresh at each index.",
                        "default_input": {"array": [-2, 1, -3, 4, -1, 2, 1, -5, 4]},
                        "code_snippet": "def max_subarray(arr):\n    best = arr[0]\n    current = arr[0]\n    for i in range(1, len(arr)):\n        current = max(arr[i], current + arr[i])\n        best = max(best, current)\n    return best",
                        "complexity": {"time": "O(n)", "space": "O(1)"}
                    },
                    "problem": {
                        "title": "Maximum Subarray Sum",
                        "function_name": "max_subarray_sum",
                        "difficulty": "MEDIUM",
                        "description": (
                            "Given an integer array `nums`, find the contiguous subarray (containing at least one number) "
                            "which has the largest sum and return its sum.\n\n"
                            "### Constraints:\n"
                            "- `1 <= nums.length <= 10^5`\n"
                            "- `-10^4 <= nums[i] <= 10^4`"
                        ),
                        "starter_code_python": (
                            "def max_subarray_sum(nums: list[int]) -> int:\n"
                            "    # Write your solution below\n"
                            "    return 0\n\n"
                            "if __name__ == '__main__':\n"
                            "    import sys\n"
                            "    lines = sys.stdin.read().split()\n"
                            "    if lines:\n"
                            "        n = int(lines[0])\n"
                            "        nums = [int(x) for x in lines[1:n+1]]\n"
                            "        print(max_subarray_sum(nums))\n"
                        ),
                        "starter_code_java": (
                            "import java.util.Scanner;\n\n"
                            "public class Main {\n"
                            "    public static int maxSubarraySum(int[] nums) {\n"
                            "        // Write your solution below\n"
                            "        return 0;\n"
                            "    }\n\n"
                            "    public static void main(String[] args) {\n"
                            "        Scanner sc = new Scanner(System.in);\n"
                            "        if (!sc.hasNextInt()) return;\n"
                            "        int n = sc.nextInt();\n"
                            "        int[] nums = new int[n];\n"
                            "        for (int i = 0; i < n; i++) nums[i] = sc.nextInt();\n"
                            "        System.out.println(maxSubarraySum(nums));\n"
                            "    }\n"
                            "}\n"
                        ),
                        "starter_code_cpp": (
                            "#include <iostream>\n"
                            "#include <vector>\n"
                            "using namespace std;\n\n"
                            "int maxSubarraySum(const vector<int>& nums) {\n"
                            "    // Write your solution below\n"
                            "    return 0;\n"
                            "}\n\n"
                            "int main() {\n"
                            "    int n;\n"
                            "    if (cin >> n) {\n"
                            "        vector<int> nums(n);\n"
                            "        for (int i = 0; i < n; ++i) cin >> nums[i];\n"
                            "        cout << maxSubarraySum(nums) << \"\\n\";\n"
                            "    }\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                        "solution_code_python": (
                            "def max_subarray_sum(nums: list[int]) -> int:\n"
                            "    best = nums[0]\n"
                            "    cur = nums[0]\n"
                            "    for x in nums[1:]:\n"
                            "        cur = max(x, cur + x)\n"
                            "        if cur > best:\n"
                            "            best = cur\n"
                            "    return best\n\n"
                            "if __name__ == '__main__':\n"
                            "    import sys\n"
                            "    lines = sys.stdin.read().split()\n"
                            "    if lines:\n"
                            "        n = int(lines[0])\n"
                            "        nums = [int(x) for x in lines[1:n+1]]\n"
                            "        print(max_subarray_sum(nums))\n"
                        ),
                        "solution_code_java": (
                            "import java.util.Scanner;\n\n"
                            "public class Main {\n"
                            "    public static int maxSubarraySum(int[] nums) {\n"
                            "        int best = nums[0];\n"
                            "        int cur = nums[0];\n"
                            "        for (int i = 1; i < nums.length; i++) {\n"
                            "            cur = Math.max(nums[i], cur + nums[i]);\n"
                            "            if (cur > best) best = cur;\n"
                            "        }\n"
                            "        return best;\n"
                            "    }\n\n"
                            "    public static void main(String[] args) {\n"
                            "        Scanner sc = new Scanner(System.in);\n"
                            "        if (!sc.hasNextInt()) return;\n"
                            "        int n = sc.nextInt();\n"
                            "        int[] nums = new int[n];\n"
                            "        for (int i = 0; i < n; i++) nums[i] = sc.nextInt();\n"
                            "        System.out.println(maxSubarraySum(nums));\n"
                            "    }\n"
                            "}\n"
                        ),
                        "solution_code_cpp": (
                            "#include <iostream>\n"
                            "#include <vector>\n"
                            "using namespace std;\n\n"
                            "int maxSubarraySum(const vector<int>& nums) {\n"
                            "    int best = nums[0];\n"
                            "    int cur = nums[0];\n"
                            "    for (size_t i = 1; i < nums.size(); ++i) {\n"
                            "        cur = max(nums[i], cur + nums[i]);\n"
                            "        if (cur > best) best = cur;\n"
                            "    }\n"
                            "    return best;\n"
                            "}\n\n"
                            "int main() {\n"
                            "    int n;\n"
                            "    if (cin >> n) {\n"
                            "        vector<int> nums(n);\n"
                            "        for (int i = 0; i < n; ++i) cin >> nums[i];\n"
                            "        cout << maxSubarraySum(nums) << \"\\n\";\n"
                            "    }\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                        "test_cases": [
                            {"stdin": "9\n-2 1 -3 4 -1 2 1 -5 4", "stdout": "6", "is_hidden": False, "explanation": "Subarray [4, -1, 2, 1] has largest sum = 6."},
                            {"stdin": "1\n1", "stdout": "1", "is_hidden": False, "explanation": "Single element array has max sum 1."},
                            {"stdin": "5\n5 4 -1 7 8", "stdout": "23", "is_hidden": False, "explanation": "All elements combined give max sum 23."},
                            {"stdin": "3\n-1 -2 -3", "stdout": "-1", "is_hidden": True},
                            {"stdin": "4\n-5 -1 -8 -2", "stdout": "-1", "is_hidden": True},
                            {"stdin": "6\n1 2 3 -10 5 6", "stdout": "11", "is_hidden": True},
                            {"stdin": "4\n-100 50 -10 60", "stdout": "100", "is_hidden": True},
                            {"stdin": "7\n-2 -3 4 -1 -2 1 5", "stdout": "7", "is_hidden": True},
                        ]
                    }
                },
                {
                    "title": "Best Time to Buy and Sell Stock",
                    "slug": "best-time-to-buy-and-sell-stock",
                    "content_type": "PROBLEM",
                    "order_index": 4,
                    "estimated_minutes": 15,
                    "recommended_prerequisites": [],
                    "content_json": {
                        "overview": "Given an array prices where prices[i] is the price of a given stock on the ith day, find the maximum profit you can achieve by choosing a single day to buy and a different day in the future to sell.",
                        "similar_to": "LeetCode #121"
                    },
                    "problem": {
                        "title": "Best Time to Buy and Sell Stock",
                        "function_name": "max_profit",
                        "difficulty": "EASY",
                        "description": (
                            "You are given an array `prices` where `prices[i]` is the price of a given stock on the `i`th day.\n\n"
                            "You want to maximize your profit by choosing a single day to buy one stock and choosing a "
                            "different day in the future to sell that stock. Return the maximum profit. If you cannot achieve "
                            "any profit, return `0`.\n\n"
                            "### Constraints:\n"
                            "- `1 <= prices.length <= 10^5`\n"
                            "- `0 <= prices[i] <= 10^4`"
                        ),
                        "starter_code_python": (
                            "def max_profit(prices: list[int]) -> int:\n"
                            "    # Write your solution below\n"
                            "    return 0\n\n"
                            "if __name__ == '__main__':\n"
                            "    import sys\n"
                            "    lines = sys.stdin.read().split()\n"
                            "    if lines:\n"
                            "        n = int(lines[0])\n"
                            "        prices = [int(x) for x in lines[1:n+1]]\n"
                            "        print(max_profit(prices))\n"
                        ),
                        "starter_code_java": (
                            "import java.util.Scanner;\n\n"
                            "public class Main {\n"
                            "    public static int maxProfit(int[] prices) {\n"
                            "        // Write your solution below\n"
                            "        return 0;\n"
                            "    }\n\n"
                            "    public static void main(String[] args) {\n"
                            "        Scanner sc = new Scanner(System.in);\n"
                            "        if (!sc.hasNextInt()) return;\n"
                            "        int n = sc.nextInt();\n"
                            "        int[] prices = new int[n];\n"
                            "        for (int i = 0; i < n; i++) prices[i] = sc.nextInt();\n"
                            "        System.out.println(maxProfit(prices));\n"
                            "    }\n"
                            "}\n"
                        ),
                        "starter_code_cpp": (
                            "#include <iostream>\n"
                            "#include <vector>\n"
                            "using namespace std;\n\n"
                            "int maxProfit(const vector<int>& prices) {\n"
                            "    // Write your solution below\n"
                            "    return 0;\n"
                            "}\n\n"
                            "int main() {\n"
                            "    int n;\n"
                            "    if (cin >> n) {\n"
                            "        vector<int> prices(n);\n"
                            "        for (int i = 0; i < n; ++i) cin >> prices[i];\n"
                            "        cout << maxProfit(prices) << \"\\n\";\n"
                            "    }\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                        "solution_code_python": (
                            "def max_profit(prices: list[int]) -> int:\n"
                            "    if not prices:\n"
                            "        return 0\n"
                            "    min_price = prices[0]\n"
                            "    best = 0\n"
                            "    for p in prices[1:]:\n"
                            "        if p - min_price > best:\n"
                            "            best = p - min_price\n"
                            "        if p < min_price:\n"
                            "            min_price = p\n"
                            "    return best\n\n"
                            "if __name__ == '__main__':\n"
                            "    import sys\n"
                            "    lines = sys.stdin.read().split()\n"
                            "    if lines:\n"
                            "        n = int(lines[0])\n"
                            "        prices = [int(x) for x in lines[1:n+1]]\n"
                            "        print(max_profit(prices))\n"
                        ),
                        "solution_code_java": (
                            "import java.util.Scanner;\n\n"
                            "public class Main {\n"
                            "    public static int maxProfit(int[] prices) {\n"
                            "        if (prices.length == 0) return 0;\n"
                            "        int minPrice = prices[0];\n"
                            "        int best = 0;\n"
                            "        for (int i = 1; i < prices.length; i++) {\n"
                            "            if (prices[i] - minPrice > best) best = prices[i] - minPrice;\n"
                            "            if (prices[i] < minPrice) minPrice = prices[i];\n"
                            "        }\n"
                            "        return best;\n"
                            "    }\n\n"
                            "    public static void main(String[] args) {\n"
                            "        Scanner sc = new Scanner(System.in);\n"
                            "        if (!sc.hasNextInt()) return;\n"
                            "        int n = sc.nextInt();\n"
                            "        int[] prices = new int[n];\n"
                            "        for (int i = 0; i < n; i++) prices[i] = sc.nextInt();\n"
                            "        System.out.println(maxProfit(prices));\n"
                            "    }\n"
                            "}\n"
                        ),
                        "solution_code_cpp": (
                            "#include <iostream>\n"
                            "#include <vector>\n"
                            "using namespace std;\n\n"
                            "int maxProfit(const vector<int>& prices) {\n"
                            "    if (prices.empty()) return 0;\n"
                            "    int min_price = prices[0];\n"
                            "    int best = 0;\n"
                            "    for (size_t i = 1; i < prices.size(); ++i) {\n"
                            "        if (prices[i] - min_price > best) best = prices[i] - min_price;\n"
                            "        if (prices[i] < min_price) min_price = prices[i];\n"
                            "    }\n"
                            "    return best;\n"
                            "}\n\n"
                            "int main() {\n"
                            "    int n;\n"
                            "    if (cin >> n) {\n"
                            "        vector<int> prices(n);\n"
                            "        for (int i = 0; i < n; ++i) cin >> prices[i];\n"
                            "        cout << maxProfit(prices) << \"\\n\";\n"
                            "    }\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                        "test_cases": [
                            {"stdin": "6\n7 1 5 3 6 4", "stdout": "5", "is_hidden": False, "explanation": "Buy on day 2 (price = 1) and sell on day 5 (price = 6), profit = 5."},
                            {"stdin": "5\n7 6 4 3 1", "stdout": "0", "is_hidden": False, "explanation": "Prices continually drop, no positive profit possible."},
                            {"stdin": "2\n1 2", "stdout": "1", "is_hidden": False, "explanation": "Buy at 1, sell at 2, profit = 1."},
                            {"stdin": "1\n10", "stdout": "0", "is_hidden": True},
                            {"stdin": "4\n3 3 3 3", "stdout": "0", "is_hidden": True},
                            {"stdin": "5\n2 4 1 7 5", "stdout": "6", "is_hidden": True},
                            {"stdin": "5\n10 20 30 40 50", "stdout": "40", "is_hidden": True},
                            {"stdin": "6\n100 50 200 10 300 5", "stdout": "290", "is_hidden": True},
                        ]
                    }
                },
                {
                    "title": "Advanced Array Problems",
                    "slug": "advanced-array-problems",
                    "content_type": "CONCEPT",
                    "order_index": 5,
                    "estimated_minutes": 20,
                    "recommended_prerequisites": [],
                    "content_json": {
                        "overview": "Combining two pointers, sliding windows, and in-place swapping enables solving complex array partition and reordering problems with zero extra memory allocation.",
                        "key_points": [
                            "Partitioning relies on maintaining an insertion pointer for valid items while scanning through with an exploration pointer.",
                            "In-place modifications achieve O(1) space complexity by avoiding duplicate arrays."
                        ],
                        "code_example": "insert_pos = 0\nfor i in range(len(nums)):\n    if nums[i] != 0:\n        nums[insert_pos], nums[i] = nums[i], nums[insert_pos]\n        insert_pos += 1",
                        "complexity": {"time": "O(n)", "space": "O(1)"}
                    },
                    "problem": {
                        "title": "Move Zeroes",
                        "function_name": "move_zeroes",
                        "difficulty": "EASY",
                        "description": (
                            "Given an integer array `nums`, move all `0`'s to the end of it while maintaining the "
                            "relative order of the non-zero elements.\n\n"
                            "You must do this in-place without making a copy of the array.\n\n"
                            "### Constraints:\n"
                            "- `1 <= nums.length <= 10^4`\n"
                            "- `-2^31 <= nums[i] <= 2^31 - 1`"
                        ),
                        "starter_code_python": (
                            "def move_zeroes(nums: list[int]) -> None:\n"
                            "    # Modify nums in-place\n"
                            "    pass\n\n"
                            "if __name__ == '__main__':\n"
                            "    import sys\n"
                            "    lines = sys.stdin.read().split()\n"
                            "    if lines:\n"
                            "        n = int(lines[0])\n"
                            "        nums = [int(x) for x in lines[1:n+1]]\n"
                            "        move_zeroes(nums)\n"
                            "        print(*(nums))\n"
                        ),
                        "starter_code_java": (
                            "import java.util.Scanner;\n\n"
                            "public class Main {\n"
                            "    public static void moveZeroes(int[] nums) {\n"
                            "        // Modify nums in-place\n"
                            "    }\n\n"
                            "    public static void main(String[] args) {\n"
                            "        Scanner sc = new Scanner(System.in);\n"
                            "        if (!sc.hasNextInt()) return;\n"
                            "        int n = sc.nextInt();\n"
                            "        int[] nums = new int[n];\n"
                            "        for (int i = 0; i < n; i++) nums[i] = sc.nextInt();\n"
                            "        moveZeroes(nums);\n"
                            "        for (int i = 0; i < n; i++) {\n"
                            "            System.out.print(nums[i] + (i < n - 1 ? \" \" : \"\"));\n"
                            "        }\n"
                            "        System.out.println();\n"
                            "    }\n"
                            "}\n"
                        ),
                        "starter_code_cpp": (
                            "#include <iostream>\n"
                            "#include <vector>\n"
                            "using namespace std;\n\n"
                            "void moveZeroes(vector<int>& nums) {\n"
                            "    // Modify nums in-place\n"
                            "}\n\n"
                            "int main() {\n"
                            "    int n;\n"
                            "    if (cin >> n) {\n"
                            "        vector<int> nums(n);\n"
                            "        for (int i = 0; i < n; ++i) cin >> nums[i];\n"
                            "        moveZeroes(nums);\n"
                            "        for (int i = 0; i < n; ++i) {\n"
                            "            cout << nums[i] << (i < n - 1 ? \" \" : \"\");\n"
                            "        }\n"
                            "        cout << \"\\n\";\n"
                            "    }\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                        "solution_code_python": (
                            "def move_zeroes(nums: list[int]) -> None:\n"
                            "    insert_pos = 0\n"
                            "    for i in range(len(nums)):\n"
                            "        if nums[i] != 0:\n"
                            "            nums[insert_pos], nums[i] = nums[i], nums[insert_pos]\n"
                            "            insert_pos += 1\n\n"
                            "if __name__ == '__main__':\n"
                            "    import sys\n"
                            "    lines = sys.stdin.read().split()\n"
                            "    if lines:\n"
                            "        n = int(lines[0])\n"
                            "        nums = [int(x) for x in lines[1:n+1]]\n"
                            "        move_zeroes(nums)\n"
                            "        print(*(nums))\n"
                        ),
                        "solution_code_java": (
                            "import java.util.Scanner;\n\n"
                            "public class Main {\n"
                            "    public static void moveZeroes(int[] nums) {\n"
                            "        int insertPos = 0;\n"
                            "        for (int i = 0; i < nums.length; i++) {\n"
                            "            if (nums[i] != 0) {\n"
                            "                int tmp = nums[insertPos];\n"
                            "                nums[insertPos] = nums[i];\n"
                            "                nums[i] = tmp;\n"
                            "                insertPos++;\n"
                            "            }\n"
                            "        }\n"
                            "    }\n\n"
                            "    public static void main(String[] args) {\n"
                            "        Scanner sc = new Scanner(System.in);\n"
                            "        if (!sc.hasNextInt()) return;\n"
                            "        int n = sc.nextInt();\n"
                            "        int[] nums = new int[n];\n"
                            "        for (int i = 0; i < n; i++) nums[i] = sc.nextInt();\n"
                            "        moveZeroes(nums);\n"
                            "        for (int i = 0; i < n; i++) {\n"
                            "            System.out.print(nums[i] + (i < n - 1 ? \" \" : \"\"));\n"
                            "        }\n"
                            "        System.out.println();\n"
                            "    }\n"
                            "}\n"
                        ),
                        "solution_code_cpp": (
                            "#include <iostream>\n"
                            "#include <vector>\n"
                            "using namespace std;\n\n"
                            "void moveZeroes(vector<int>& nums) {\n"
                            "    int insert_pos = 0;\n"
                            "    for (int i = 0; i < (int)nums.size(); ++i) {\n"
                            "        if (nums[i] != 0) {\n"
                            "            swap(nums[insert_pos], nums[i]);\n"
                            "            insert_pos++;\n"
                            "        }\n"
                            "    }\n"
                            "}\n\n"
                            "int main() {\n"
                            "    int n;\n"
                            "    if (cin >> n) {\n"
                            "        vector<int> nums(n);\n"
                            "        for (int i = 0; i < n; ++i) cin >> nums[i];\n"
                            "        moveZeroes(nums);\n"
                            "        for (int i = 0; i < n; ++i) {\n"
                            "            cout << nums[i] << (i < n - 1 ? \" \" : \"\");\n"
                            "        }\n"
                            "        cout << \"\\n\";\n"
                            "    }\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                        "test_cases": [
                            {"stdin": "5\n0 1 0 3 12", "stdout": "1 3 12 0 0", "is_hidden": False, "explanation": "Non-zero elements 1, 3, 12 maintain order, zeroes placed at end."},
                            {"stdin": "1\n0", "stdout": "0", "is_hidden": False, "explanation": "Single zero stays 0."},
                            {"stdin": "3\n1 2 3", "stdout": "1 2 3", "is_hidden": False, "explanation": "No zeroes, array unchanged."},
                            {"stdin": "4\n0 0 0 1", "stdout": "1 0 0 0", "is_hidden": True},
                            {"stdin": "4\n1 0 0 0", "stdout": "1 0 0 0", "is_hidden": True},
                            {"stdin": "5\n-1 0 2 0 -3", "stdout": "-1 2 -3 0 0", "is_hidden": True},
                            {"stdin": "2\n0 0", "stdout": "0 0", "is_hidden": True},
                            {"stdin": "6\n4 0 5 0 0 6", "stdout": "4 5 6 0 0 0", "is_hidden": True},
                        ]
                    }
                },
            ],
        },
    ],
}

