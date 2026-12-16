#include "SortingVisualizer.h"
#include <iostream>

int SortingVisualizer::getCompareCount() const{
	return compareCount;
}
int SortingVisualizer::getSwapCount() const{
	return swapCount;
}	
void SortingVisualizer::print() const{
	int n=a.size();
	for(int i=0;i<n;i++){
		std::cout<<a[i];
		if(i!=n-1) std::cout<<",";
	}
}

void SortingVisualizer::inputData(){
	int x;
	while(std::cin>>x){
		a.push_back(x);
	}
} 

void SortingVisualizer::bubbleSort(){	
	bool is_change;
	int temp,n=a.size();
	for(int i=0;i<n-1;i++){
		is_change=0;
		std::cout<<"\n第"<<i+1<<"轮\n"; 
		for(int j=0;j<n-i-1;j++){
			std::cout<<"比较"<<a[j]<<"和"<<a[j+1]<<"\n";
			compareCount++;
			if(a[j]>a[j+1]){
				is_change=1;
				temp=a[j+1];
				a[j+1]=a[j];
				a[j]=temp;
				swapCount++;
				std::cout<<"发生交换:";
				print();
				std::cout<<"\n"; 
			}else{
				std::cout<<"无需交换\n";
			}
			
		}
		if(!is_change) break;	
	}
	std::cout << '\n' << '\n';
	std::cout << "--------------------\n";	
} 

void SortingVisualizer::printResult() const{
	std::cout << "\n--------------------\n";
	std::cout << "\n最终排序:";
	print();
	std::cout<<"\ncompareCount="<<getCompareCount()<<'\n';
	std::cout<<"swapCount="<<getSwapCount()<<'\n';
}

void SortingVisualizer::printInitial() const {
	std::cout << "--------------------\n";
	std::cout << "\n初始数组：";
	print();
	std::cout << '\n' << '\n';
}
