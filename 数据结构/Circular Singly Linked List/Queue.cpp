#pragma once
#include <iostream>
using namespace std;

template <typename T>
struct LinkNode
{
    T data;
    LinkNode<T>* next;

    LinkNode() : next(NULL) {}
    LinkNode(T d) : data(d), next(NULL) {}
};

template <typename T>
class Queue
{
public:
    LinkNode<T>* rear;

    Queue();
    ~Queue();

    bool empty() const;
    bool push(T e);
    bool pop(T& e);
    bool gethead(T& e);
    bool getbottom(T& e);
    bool display() const;

    Queue(const Queue<T>& other);
    Queue<T>& operator=(const Queue<T>& other);
};

template <typename T>
Queue<T>::Queue() : rear(NULL)
{
}

template <typename T>
Queue<T>::~Queue()
{
    if (rear == NULL)
        return;

    LinkNode<T>* p = rear->next;
    rear->next = NULL;

    while (p != NULL)
    {
        LinkNode<T>* temp = p;
        p = p->next;
        delete temp;
    }

    rear = NULL;
}

template <typename T>
bool Queue<T>::empty() const
{
    return rear == NULL;
}

template <typename T>
bool Queue<T>::push(T e)
{
    LinkNode<T>* p = new LinkNode<T>(e);

    if (empty())
    {
        p->next = p;
    }
    else
    {
        p->next = rear->next;
        rear->next = p;
    }

    rear = p;
    return true;
}

template <typename T>
bool Queue<T>::pop(T& e)
{
    if (empty())
        return false;

    LinkNode<T>* p = rear->next;
    e = p->data;

    if (p == rear)     
        rear = NULL;
    else
        rear->next = p->next;

    delete p;
    return true;
}

template <typename T>
bool Queue<T>::gethead(T& e)
{
    if (empty())
        return false;

    e = rear->next->data;
    return true;
}

template <typename T>
bool Queue<T>::getbottom(T& e)
{
    if (empty())
        return false;

    e = rear->data;
    return true;
}

template <typename T>
bool Queue<T>::display() const
{
    if (empty())
    {
        cout << endl;
        return false;
    }

    LinkNode<T>* p = rear->next;

    do
    {
        cout << p->data;
        if (p != rear)
            cout << ",";

        p = p->next;
    } while (p != rear->next);

    cout << endl;
    return true;
}

template <typename T>
Queue<T>::Queue(const Queue<T>& other) : rear(NULL)
{
    Queue<T> temp;

    if (!other.empty())
    {
        LinkNode<T>* p = other.rear->next;

        do
        {
            temp.push(p->data);
            p = p->next;
        } while (p != other.rear->next);
    }

    rear = temp.rear;
    temp.rear = NULL;
}

template <typename T>
Queue<T>& Queue<T>::operator=(const Queue<T>& other)
{
    if (this == &other)
        return *this;

    Queue<T> temp(other);

    LinkNode<T>* oldRear = rear;
    rear = temp.rear;
    temp.rear = oldRear;

    return *this;
}
