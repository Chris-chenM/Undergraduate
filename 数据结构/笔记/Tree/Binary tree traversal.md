# 一、前序遍历（Preorder）
## 遍历规则

```
① 访问根结点
② 前序遍历左子树
③ 前序遍历右子树
```

简称：**根左右**。

```
                  A①
                /    \
              B②      C⑤
             /  \    /  \
           D③   E④ F⑥   G⑦
```

**前序遍历结果：`ABDECFG`**

## 递归代码实现

```
void preorder(TreeNode* root) {
    if (root == nullptr)
        return;

    cout << root->data;      // 根
    preorder(root->left);    // 左
    preorder(root->right);   // 右
}
```

# 二、中序遍历（Inorder）
## 遍历规则

```
① 中序遍历左子树
② 访问根结点
③ 中序遍历右子树
```

简称：**左根右**。

```
                  A④
                /    \
              B②      C⑥
             /  \    /  \
           D①   E③ F⑤   G⑦
```

**中序遍历结果：`DBEAFCG`**

## 递归代码实现
```
void inorder(TreeNode* root) {
    if (root == nullptr)
        return;

    inorder(root->left);     // 左
    cout << root->data;      // 根
    inorder(root->right);    // 右
}
```

## 三、后序遍历（Postorder）
##  遍历规则

```
① 后序遍历左子树
② 后序遍历右子树
③ 访问根结点
```

简称：**左右根**。

```
                  A⑦
                /    \
              B③      C⑥
             /  \    /  \
           D①   E② F④   G⑤
```

**后序遍历结果：`DEBFGCA`**

## 递归代码实现
```
void postorder(TreeNode* root) {
    if (root == nullptr)
        return;

    postorder(root->left);   // 左
    postorder(root->right);  // 右
    cout << root->data;      // 根
}
```
## 释放二叉树内存要使用后序遍历

```
delete root->left;
delete root->right;
delete root;
```
先处理左子树，再处理右子树，最后处理根结点。
避免访问已失效的对象

# 四、层次遍历（Level Order）
最符合人类日常阅读习惯的遍历方式。
```
                  A①
                /    \
              B②      C③
             /  \    /  \
           D④   E⑤ F⑥   G⑦
```

**层次遍历结果：`ABCDEFG`**
它的代码实现通常需要队列（Queue）。

# 五、四种遍历方式总结

对于同一棵二叉树：

```
                  A
                /   \
               B     C
              / \   / \
             D   E F   G
```

|遍历方式|规则|结果|
|---|---|---|
|前序|**根**左右|`ABDECFG`|
|中序|左**根**右|`DBEAFCG`|
|后序|左右**根**|`DEBFGCA`|
|层序|逐层访问|`ABCDEFG`|

这里有一个非常简单的记忆方法。

```
前序： 根   左   右
中序： 左   根   右
后序： 左   右   根
```

- 前序、中序、后序的区别在于根结点的访问时机。
- 三种方式始终都是先遍历左子树，再遍历右子树。
- 每一棵子树都遵循相同的规则。