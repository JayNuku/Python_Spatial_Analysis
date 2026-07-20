import pandas as pd

customer_review = pd.DataFrame({'Bob': ['I like it.', 'It was awful.'],
              'Sue':['Pretty good.','Bland.']},
              index=['Product A', 'Product B'])
## To lable the rows as you want use the index
work_output = pd.DataFrame({'Yes':[50, 21,46],'No':[131, 21, 47], 'Maybe': [68,12,456]},
                           index= ['Table 1','Table 2', 'Table 3'])
print(work_output)
print(customer_review)

work_series = pd.Series([1,2,3,4,5,6,7,8])
print(work_series)

## Assigning lables to the series row
Labled_series = pd.Series([39, 27, 46,58], index = ['2015 Sales', '2016 Sales', '2017 Sales', '2018 Sales'],
                          name = 'Product A')
print(Labled_series)