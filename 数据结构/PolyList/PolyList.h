#include <iostream>
#include <cmath>
using namespace std;

struct PolyNode
{
	double coef;
	int exp;
	PolyNode* next;
	PolyNode():next(NULL){}
	PolyNode(double c,int e)
	{
		coef=c;
		exp=e;
		next=NULL;
	}
};

class PolyList
{
public:
	PolyNode* head;
	PolyList()
	{
		head=new PolyNode();
	}
	PolyList(const PolyList& other);
	~PolyList()
	{
		PolyNode* pre=head,*p=pre->next;
		while(p!=NULL)
		{
			delete pre;
			pre=p;p=p->next;
		}
		delete pre;
	}
	void CreateList(char* fname);
	void Sort();
	void DispPoly();
	void PolyAdd(PolyList&A,PolyList&B,PolyList&C);
	void PolySubstract(PolyList&A,PolyList&B,PolyList&C);
	void PolyMultiply(PolyList&A,PolyList&B,PolyList&C);
	double value(double xValue);
	void insertOrder(PolyNode* p);
};

PolyList::PolyList(const PolyList& other)
{
    head=new PolyNode(0, 0); 
    head->next = NULL;

    PolyNode* r = head;
    PolyNode* s = other.head->next;
    while (s != NULL) {
        r->next = new PolyNode(s->coef, s->exp);
        r = r->next;
        s = s->next;
    }
    r->next = NULL;
}

void PolyList::CreateList(char* fname) 
{
    FILE* fp = fopen(fname, "r");
    if (fp == NULL) {
        printf("´ò¿ª´íÎó: %s\n", fname);
        return;
    }

    PolyNode* s, *r;
    double c;
    int n, e;
    if (fscanf(fp, "%d", &n) != 1) {
        fclose(fp);
        return;
    }
    r = head;
    for (int i = 0; i < n; i++)
    {
        if (fscanf(fp, "%lf %d", &c, &e) == 2) 
        {
            s = new PolyNode(c, e);
            r->next = s;
            r = s;
        }
    }
    r->next = NULL;
    fclose(fp);
}

void PolyList::Sort()
{
	PolyNode* p,*pre,*q;
	q=head->next;
	if(q==NULL)return;
	p=head->next->next;
	if(p==NULL)return;
	q->next=NULL;
	while(p!=NULL)
	{
		q=p->next;
		pre=head;
		while(pre->next!=NULL&&pre->next->exp>p->exp)
			pre=pre->next;
		p->next=pre->next;
		pre->next=p;
		p=q;
	}
} 
 
void PolyList::DispPoly()
{
	bool first=true;
	PolyNode* p=head->next;
	while(p!=NULL)
	{
		if(first)
		{
			printf("[%.1f,%d]",p->coef,p->exp);
			first=false;
		}else
			printf("[%.1f,%d]",p->coef,p->exp);
		p=p->next;	
	}
	printf("\n");
}

void PolyList::PolyAdd(PolyList&A,PolyList&B,PolyList&C)
{
	PolyNode* pa=A.head->next;
	PolyNode* pb=B.head->next;
	PolyNode* s,*r;
	double c;
	r=C.head;
	while(pa!=NULL&&pb!=NULL)
	{
		if(pa->exp>pb->exp)
		{
			s=new PolyNode(pa->coef,pa->exp);
			r->next=s;r=s;
			pa=pa->next;
		}else if(pa->exp<pb->exp)
		{
			s=new PolyNode(pb->coef,pb->exp);
			r->next=s;r=s;
			pb=pb->next;
		}else{
			c=pa->coef+pb->coef;
			if(c!=0)
			{
				s=new PolyNode(c,pa->exp);
				r->next=s;r=s;
			}
			pa=pa->next;
			pb=pb->next;
		}	
	}
	if(pb!=NULL)pa=pb;
	while(pa!=NULL)
	{
		s=new PolyNode(pa->coef,pa->exp);
		r->next=s;r=s;
		pa=pa->next;
	}
	r->next=NULL;
}
 
void PolyList::PolySubstract(PolyList&A,PolyList&B,PolyList&C) 
{
	PolyNode* pa=A.head->next;
	PolyNode* pb=B.head->next;
	PolyNode* s,*r;
	double c;
	r=C.head;
	while(pa!=NULL&&pb!=NULL)
	{
		if(pa->exp>pb->exp)
		{
			s=new PolyNode(pa->coef,pa->exp);
			r->next=s;r=s;
			pa=pa->next;
		}else if(pa->exp<pb->exp)
		{
			s=new PolyNode(-(pb->coef),pb->exp);
			r->next=s;r=s;
			pb=pb->next;
		}else{
			c=pa->coef-pb->coef;
			if(c!=0)
			{
				s=new PolyNode(c,pa->exp);
				r->next=s;r=s;
			}
			pa=pa->next;
			pb=pb->next;
		}	
	}
	while(pb!=NULL)
	{
		s=new PolyNode(-(pb->coef),pb->exp);
		r->next=s;r=s;
		pb=pb->next;
	
	}
	while(pa!=NULL)
	{
		s=new PolyNode(pa->coef,pa->exp);
		r->next=s;r=s;
		pa=pa->next;
	}
	r->next=NULL;
}
 
void PolyList::PolyMultiply(PolyList& A,PolyList& B,PolyList& C)
{

    PolyNode* p = C.head->next;
    while (p != NULL) {
        PolyNode* q = p->next;
        delete p;
        p = q;
    }
    C.head->next = NULL;
    for (PolyNode* pa = A.head->next; pa != NULL; pa = pa->next) {
        for (PolyNode* pb = B.head->next; pb != NULL; pb = pb->next) {
            double c = pa->coef * pb->coef;
            int e = pa->exp + pb->exp;
            
            if (c == 0) continue; 
            PolyNode* newNode = new PolyNode(c, e);
            C.insertOrder(newNode);
        }
    }
}

double PolyList::value(double xValue)
{
    double result=0.0; 
    PolyNode*p=head->next;
    while (p!=NULL)
    {
        result+=p->coef*pow(xValue, p->exp);
        p=p->next;
    }
    return result;
}

void PolyList::insertOrder(PolyNode* p)
{
    if (p==NULL) return;
    PolyNode* prev=head;
    PolyNode* cur=head->next;
    while (cur!=NULL&&cur->exp>p->exp) {
        prev=cur;
        cur=cur->next;
    }
    if (cur!=NULL&&cur->exp==p->exp) {
        cur->coef += p->coef;
        delete p;
        if (cur->coef==0.0) {
            prev->next=cur->next;
            delete cur;
        }
    } else {
        p->next=cur;
        prev->next=p;
    }
}
 
 
 
 
 
 
 
 
 
 
 
 
 
 
 
 
 
