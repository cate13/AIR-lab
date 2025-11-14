import csv
with open('Teenager_GoodReads.csv', 'r', encoding='utf-8') as file:
    reader = csv.DictReader(file)
    age_field = reader.fieldnames[-1]
    title_field = reader.fieldnames[3]
    for row in reader:
        title = (row.get(title_field) or "").strip()
        age = (row.get(age_field) or "").strip()
        if age and title:
            print(f"{title}: {age}")