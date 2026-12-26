# 一、单链表的存储结构

**链表靠指针把结点连起来，结点在内存中可以不连续。** 抓住丝巾的一端就能顺着找到另一端。对单链表来说，这一端就是头指针 `head`。

![[DS-Linked-List-1.png|540]]

## 1、头指针、头结点与首元结点

- **头指针**保存链表入口的地址。
- **头结点**是可选的辅助结点，通常不存放有效数据。
- **首元结点**是第一个真正存放数据的结点。

以下代码统一采用**不带头结点**的单链表。`head == nullptr` 表示空表，`next` 存放后继结点的地址。

```cpp
struct Node {
    int data;
    Node* next;
};
Node* head = nullptr;
```

## 2、新建与遍历

![[DS-Linked-List-2.jpg|540]]

```cpp
Node* makeNode(int x) {
    return new Node{x, nullptr};
}

void print(const Node* p) {
    for (; p; p = p->next)
        std::cout << p->data << ' ';
}
```

遍历时把 `head` 传给局部指针 `p`，这样打印结束后仍然能找到链表入口。

# 二、插入与删除

## 1、头插法与尾插法

把结点想成火车车厢。每次都接在车头，最后接上的车厢最先看到。每次都接在车尾，遍历顺序就与输入一致。

| 输入 | 头插 | 尾插 |
| --- | --- | --- |
| 10 | 10 | 10 |
| 20 | 20 → 10 | 10 → 20 |
| 30 | 30 → 20 → 10 | 10 → 20 → 30 |

```cpp
void pushFront(Node*& h, int x) {
    h = new Node{x, h};
}

void pushBack(Node*& h, Node*& tail, int x) {
    Node* p = makeNode(x);
    if (tail) tail->next = p;
    else h = p;
    tail = p;
}
```

头插和维护尾指针的尾插均为 $O(1)$。尾插建表时，`h` 和 `tail` 初始均为空。若混用其他操作，必须同步维护尾指针。

## 2、在第 i 个位置插入或删除

位置从 1 开始。用 `Node*&` 接收头指针，修改首元结点时，调用者的头指针也会更新。

```cpp
bool insertAt(Node*& h, int i, int x) {
    if (i < 1) return false;
    if (i == 1) { pushFront(h, x); return true; }
    Node* p = h;
    for (int k = 1; p && k < i - 1; ++k) p = p->next;
    if (!p) return false;
    p->next = new Node{x, p->next};
    return true;
}

bool eraseAt(Node*& h, int i) {
    if (i < 1 || !h) return false;
    Node* victim = h;
    if (i == 1) h = h->next;
    else {
        Node* p = h;
        for (int k = 1; p && k < i - 1; ++k) p = p->next;
        if (!p || !p->next) return false;
        victim = p->next;
        p->next = victim->next;
    }
    delete victim;
    return true;
}
```

**先接好后面的车厢，再释放要删除的车厢。** 找前驱最坏需要 $O(n)$，找到后改指针只要 $O(1)$。

# 三、反转单链表

## 1、迭代法

```cpp
Node* reverseList(Node* cur) {
    Node* prev = nullptr;
    while (cur) {
        Node* next = cur->next;
        cur->next = prev;
        prev = cur;
        cur = next;
    }
    return prev;
}
```

调用 `head = reverseList(head);`。每轮先保存后继，再反转当前指针，最后将两个工作指针向前移动。时间 $O(n)$，辅助空间 $O(1)$。

## 2、递归法

原链表如下。

![[DS-Linked-List-3.jpg|540]]

先递到最后一个结点，记住新表头。

![[DS-Linked-List-4.jpg|540]]

返回时，原来的后继指向当前结点，当前结点断开旧链接。

![[DS-Linked-List-5.jpg|540]]

![[DS-Linked-List-6.jpg|540]]

![[DS-Linked-List-7.jpg|540]]

```cpp
Node* reverseRec(Node* p) {
    if (!p || !p->next) return p;
    Node* first = reverseRec(p->next);
    p->next->next = p;
    p->next = nullptr;
    return first;
}
```

调用 `head = reverseRec(head);`。时间和辅助空间均为 $O(n)$。

# 四、顺序打印与逆序打印

```cpp
void printRec(const Node* p) {
    if (!p) return;
    std::cout << p->data << ' ';
    printRec(p->next);
}
```

把输出语句移到递归调用之后，输出顺序就会反过来。**逆序打印不会改变指针方向。** 具体过程见 [[递归与单链表]]。

# <font color="#d83931">五、错题整理</font>

## <font color="#d83931">· 空表为什么会访问越界？</font>

原先用 `while (cur->next != nullptr)`，空表中 `cur` 已经为空，读取 `cur->next` 就会出错。改用 `while (cur)` 后，空表直接返回空指针，尾结点也能在循环内处理。

---
[Notion 原笔记 · Linked List](https://app.notion.com/p/416c46251b8b8097a8cbe5663c967767)
