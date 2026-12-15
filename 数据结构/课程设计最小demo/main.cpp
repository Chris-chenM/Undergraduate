#include <iostream>
#include <vector>

void print(const std::vector<int>& a){
	for(int i=0;i<a.size();i++){
		std::cout<<a[i];
		if(i!=a.size()-1) std::cout<<",";
	}
}

int main(){
	int x;
	std::vector<int> a = {};
	while(std::cin>>x){
		a.push_back(x);
	}
	
	int temp,n=a.size();
	std::cout << "--------------------\n";
	std::cout<<"\n初始数组：";
	print(a);
	std::cout<<'\n'<<'\n';
	std::cout << "--------------------\n";
	bool is_change;
	int compareCount = 0;
	int swapCount = 0;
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
				print(a);
				std::cout<<"\n"; 
			}else{
				std::cout<<"无需交换\n";
			}
			
		}
		if(!is_change) break;	
	}
	
	std::cout << "\n--------------------\n";
	std::cout<<"\n最终排序:"; 
	print(a);
	std::cout<<"\ncompareCount="<<compareCount<<'\n';
	std::cout<<"swapCount="<<swapCount<<'\n';
	std::cout<<"\n";	
} 
