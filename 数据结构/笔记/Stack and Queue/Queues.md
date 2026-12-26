# 一、队列的抽象数据类型

**队尾插入，队头删除，遵循<font color="#d83931">先进先出</font>（FIFO）。** 依次进入 10、20、30，最先离开的是 10。对照 [[Stacks]]，同样的输入在连续入栈后首先弹出 30。

| 操作 | 含义 |
| --- | --- |
| `empty()` | 判断队列是否为空 |
| `push(x)` | 在队尾加入 x |
| `pop(x)` | 用 x 接收队头元素并将其删除 |
| `getHead(x)` | 只读取队头元素 |

# 二、顺序队列

用连续空间存放元素。这里约定 `front` 指向队头的前一个位置，`rear` 指向队尾元素。

![[DS-Queues-1.jpg|540]]

## 1、非循环队列

![[DS-Queues-2.jpg|540]]

初始 `front = rear = -1`。队空时二者相等。若 `rear == MaxSize - 1`，队尾已经到达数组末端。

- 入队前检查队尾位置，再执行 `data[++rear] = x`。
- 出队前检查队空，再执行 `x = data[++front]`。

**假溢出**发生在数组前面还有空位，队尾却无法继续向后移动时。例如长度为 5 的数组，入队 5 次后再出队 2 次，`front = 1`、`rear = 4`。此时有两个空位，普通顺序队仍无法入队。

## 2、循环队列

![[DS-Queues-3.jpg|540]]

下标走到数组末端后，用取余运算回到 0。这里令 `front = rear = 0`，保留一个空位区分队满和队空。

| 判断或操作 | 表达式 |
| --- | --- |
| 队空 | `front == rear` |
| 队满 | `(rear + 1) % MaxSize == front` |
| 队列长度 | `(rear - front + MaxSize) % MaxSize` |
| 实际容量 | `MaxSize - 1` |

```cpp
struct CircularQueue {
    static constexpr int MaxSize = 5;
    int data[MaxSize];
    int front = 0, rear = 0;
    bool empty() const { return front == rear; }
    bool push(int x) {
        int next = (rear + 1) % MaxSize;
        if (next == front) return false;
        rear = next;
        data[rear] = x;
        return true;
    }
    bool getHead(int& x) const {
        if (empty()) return false;
        x = data[(front + 1) % MaxSize];
        return true;
    }
    bool pop(int& x) {
        if (!getHead(x)) return false;
        front = (front + 1) % MaxSize;
        return true;
    }
};
```

# 三、链队

用不带头结点的 [[Linked List]] 实现。`front` 直接指向首元结点，`rear` 指向尾结点。两端操作均为 $O(1)$。

1. 空队时两个指针都为 `nullptr`。
2. 入队时将新结点接到队尾，更新 `rear`。若原队为空，`front` 也要指向它。
3. 出队时保存首元结点，向后移动 `front` 并释放旧结点。若队列变空，`rear` 也要置空。

# <font color="#d83931">四、错题整理</font>

## <font color="#d83931">· 指针相等一定表示队空吗？</font>

无头结点的链队只剩一个结点时，两个指针也相等。此时要用 `front == nullptr` 判空。

## <font color="#d83931">· 循环队列绕回后怎样算长度？</font>

当数组长度为 5，`front = 3`、`rear = 1` 时，有效下标依次为 4、0、1。代入公式得 $(1-3+5)\bmod 5=3$。

---
[Notion 原笔记 · Queues](https://app.notion.com/p/41dc46251b8b80138eb2e40a0a6003ab)
