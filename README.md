# BACT-O-MATIC

## How to load intial data into the DB.
Make sure your schema is up to date by running the following command:
```bash 
python manage.py makemigrations
python manage.py migrate
```

Then run the following commands to load the initial data and initialize groups:

```bash
python manage.py load_data
python manage.py init_groups
```

To generate the UML diagram whithout auto-generated tables like LogEntry, run the following command:
```bash
python manage.py graph_models -a -o my_project.png --exclude-models LogEntry,Session,ContentType,AbstractBaseSession,AbstractBaseUser,PermissionsMixin
```


If you wish to perfom tests simply run: 
```bash
python manage.py test annot.tests.LoadDataTestCase
```