# 一、栈的抽象数据类型

**栈只允许在栈顶插入和删除，遵循<font color="#d83931">后进先出</font>（LIFO）。**

| 操作 | 含义 | 栈底到栈顶的变化 |
| --- | --- | --- |
| `push(10)` | 入栈 | 10 |
| `push(20)` | 入栈 | 10、20 |
| `getTop(x)` | 读取栈顶，x 得到 20 | 10、20 |
| `pop(x)` | 出栈，x 得到 20 | 10 |
| `empty()` | 判断是否为空，返回假 | 10 |

# 二、栈的实现

## 1、顺序栈（Array Stack）

`top` 始终指向当前栈顶，空栈时为 $-1$。入栈先移动下标，出栈先读取数据。

```cpp
struct ArrayStack {
    static constexpr int MaxSize = 101;
    int data[MaxSize];
    int top = -1;
    bool empty() const { return top == -1; }
    bool push(int x) {
        if (top == MaxSize - 1) return false;
        data[++top] = x;
        return true;
    }
    bool getTop(int& x) const {
        if (empty()) return false;
        x = data[top];
        return true;
    }
    bool pop(int& x) {
        if (!getTop(x)) return false;
        --top;
        return true;
    }
};
```

## 2、链栈（Linked Stack）

沿用 [[Linked List]] 的 `Node` 定义。把首元结点当栈顶，入栈就是头插，出栈就是删除首元结点。无需预设固定容量，实际大小受可用内存限制。

```cpp
void push(Node*& top, int x) {
    top = new Node{x, top};
}
bool pop(Node*& top, int& x) {
    if (!top) return false;
    Node* p = top;
    x = p->data;
    top = p->next;
    delete p;
    return true;
}
```

# 三、栈的应用

## 1、中缀转后缀

以 `A+B*C` 为例，操作数直接输出，运算符暂存到栈中。对左结合的加减乘除，遇到新运算符时先弹出优先级大于或等于它的栈顶运算符，遇到左括号就停。

| 读入 | 栈底到栈顶 | 输出 |
| --- | --- | --- |
| A | 空 | A |
| + | + | A |
| B | + | AB |
| * | +、* | AB |
| C | +、* | ABC |
| 结束 | 空 | ABC*+ |

## 2、迷宫回溯

每走入一个新位置就压栈并标记。遇到死路就弹出当前位置，回到上一个还有方向可尝试的位置。函数调用也有类似的返回过程，见 [[递归]]。

# <font color="#d83931">四、错题整理</font>

## <font color="#d83931">· push 和 pop 分别是什么操作？出栈时能先移动栈顶指针吗？</font>

**`push` 入栈，`pop` 出栈。** 若栈中只剩一个元素，`top = 0`，此时先执行 `--top` 再读取数组就会访问 `data[-1]`。正确顺序是 `x = data[top--]`，并且要先判空。

---
[Notion 原笔记 · Stacks](https://app.notion.com/p/41cc46251b8b8034b50fcabbe49918f3)
