# 一、二叉搜索树的定义

**二叉搜索树（BST）是一种按数值大小组织节点的二叉树。** 它最有用的地方是：查找一个数时，每比较一次，就能排除一整棵子树。

先假设树中没有重复值。对树里的**每个节点**，都要满足：

$\text{左子树中的所有值}<\text{当前节点的值}<\text{右子树中的所有值}$

![[DS-Binary-Search-Tree-1.png|540]]

**查找耗时取决于树高**：树高为h时，最坏查找时间是O(h)；平衡时是 O(log n)，退化成链时则是 O(n)。

# 二、基本代码实现

```cpp
struct BSTNode {
	int data;
	BSTNode* left;
	BSTNode* right;
};
BSTNode* root = nullptr;  // 空树
```

```cpp
BSTNode* GetNewNode(int data){
	BSTNode* newNode=new BSTNode;
	newNode->data=data;
	newNode->left=NULL;
	newNode->right=NULL;
	return newNode;
}
```

```cpp
BSTNode* Insert(BSTNode* root,int data){
	if(root==NULL){
		root= GetNewNode(data);
		return root;
	}
	else if(root->data > data){
		root->left=Insert(root->left,data);
	}else if (root->data < data) {
		root->right=Insert(root->right,data);
	}
	return root;
}
```

调用时写 `root = Insert(root, data);`，空树第一次插入时，返回值就是新根。这里遇到重复值保持原树不变。

# 三、查找与中序遍历

```cpp
const BSTNode* Search(const BSTNode* p, int key) {
    while (p && p->data != key)
        p = key < p->data ? p->left : p->right;
    return p;
}
```

依次插入 8、3、10、6。查找 6 时，先由 8 向左走到 3，再由 3 向右走到 6。中序遍历得到 `3 6 8 10`，正好按关键字升序排列。

# <font color="#d83931">四、错题整理</font>

## <font color="#d83931">· 只比较直接孩子就够了吗？</font>

根为 8，左孩子为 3，3 的右孩子为 9。虽然 $3<8$、$9>3$，但 9 位于 8 的左子树中，违反了整棵左子树都小于根的条件。

相关笔记　[[Binary Tree]] · [[Binary tree traversal]]

---
[Notion 原笔记 · Binary Search Tree](https://app.notion.com/p/426c46251b8b806db6b6c2e73f6db25d)
