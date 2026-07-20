import pandas as pd

###Fruit = pd.DataFrame({'Apples': [30], 'Bananas': [21], 'Oranges': [46]})
##print(Fruit)

##Rruits = pd.DataFrame([[30, 21]], columns=['Apples', 'Bananas'])
##print(Rruits)


Remote = pd.DataFrame([[30,40,50]], columns=['2015 Sales', '2016 Sales', '2017 Sales'], index=['Apples', 'Bananas', 'Oranges'])
Remote.to_csv('fruit_sales.csv') ## to save the dataframe as a csv file
print(Remote)

fruit_sales = pd.DataFrame([[35, 21], [41, 34]], columns=['Apples', 'Bananas'], index=['2015 Sales', '2016 Sales'])
fruit_sales.to_csv('fruit_sales2.csv') ## to save the dataframe as a csv file
##print(fruit_sales)

##output = pd.Series([30, 21, 46], index=['Apples', 'Bananas', 'Oranges'], name='Fruit Sales')
##print(output)

quantities = ['4 cups', '1 cup', '2 large', '1 can']
ingredients = ['Flour', 'Milk', 'Eggs', 'Spam']
recipe = pd.Series(quantities, index=ingredients, name='Cake Recipe')
recipe.to_csv('cake_recipe.csv') ## to save the series as a csv file   
print(recipe)