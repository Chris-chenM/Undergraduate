# 一、双向链表的基本概念

**每个结点用 `prev` 找前驱，用 `next` 找后继。** 相比 [[Linked List]]，多出的指针使我们在已知结点地址时可以直接找到它的前驱。

```cpp
struct DNode {
    int data;
    DNode *prev, *next;
};

DNode* makeDNode(int x) {
    return new DNode{x, nullptr, nullptr};
}
```

# 二、删除指定结点

假设链表不带头结点，`p` 指向表内结点。删除 `A ↔ B ↔ C` 中的 B，要让 A 的后继指向 C，再让 C 的前驱指向 A。

```cpp
void erase(DNode*& head, DNode* p) {
    if (!p) return;
    if (p->prev) p->prev->next = p->next;
    else head = p->next;
    if (p->next) p->next->prev = p->prev;
    delete p;
}
```

若另设尾指针，删除尾结点时也要在释放前更新它。

# <font color="#d83931">三、错题整理</font>

## <font color="#d83931">· 双链表删除一定是常数时间吗？</font>

已知结点地址时，改链为 $O(1)$。若只给序号，定位结点最坏仍需 $O(n)$。

## <font color="#d83931">· 一个结点一定占 12 字节吗？</font>

若 `int` 和指针各占 4 字节，常见布局下单链表结点占 8 字节，双链表结点占 12 字节。64 位环境中指针常占 8 字节，考虑内存对齐后两者常为 16 和 24 字节。实际以 `sizeof` 为准。

---
[Notion 原笔记 · Doubly Linked List](https://app.notion.com/p/41cc46251b8b806ab2a9c1fc566617b9)

