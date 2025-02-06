![Version](https://img.shields.io/badge/Version-v1.00-blue?style=flat-square)
![Django](https://img.shields.io/badge/Django-4.2.17-green?style=flat-square&logo=django)
![SQLite](https://img.shields.io/badge/SQLite-3-red?style=flat-square&logo=sqlite)
![JavaScript](https://img.shields.io/badge/JavaScript-ES6+-yellow?style=flat-square&logo=javascript)
![CSS](https://img.shields.io/badge/CSS3-Styling-blue?style=flat-square&logo=css3)


# BACT-O-MATIC

Contributors :
- Maiwen Demeulle
- Georges Hanna
- Noémie Bozier
- Anakim Gualdoni

## 1. Objective.

**Bact-O-Matic** is a bioinformatics platform designed to facilitate the analysis and annotation of bacterial genomes.  

The objective of this project is to provide a user-friendly and efficient tool for researchers and microbiologists to explore genomic data, perform sequence-based searches, and contribute to collaborative genome annotation.  

The platform enables users to retrieve and analyze genetic information, including genes, proteins, and genomic sequences, through an intuitive search system. Additionally, **Bact-O-Matic** incorporates a validation system for annotations, ensuring data accuracy and reliability.  

Beyond local database searches, **Bact-O-Matic** also supports external queries to tools like **BLAST** and other genomic databases, allowing users to compare sequences against broader datasets and gain deeper biological insights.  

By offering a streamlined workflow for genome exploration and annotation, **Bact-O-Matic** aims to enhance the accessibility and usability of bacterial genomic data for the scientific community.  

## 2. Environment Setup.

First clone the repository in your working directory :
```bash 
git clone git@github.com:noemie-bozier/Bact-O-Matic.git
cd Bact-O-Matic
```

If you don't already have virtualenv installed run the following command:
```bash 
pip install virtualenv
```


To create your new environment run the following command :
```bash 
virtualenv .venv
```

Then run the following command to enter the virtual environment :
```bash 
source .venv/bin/activate 
```

To install the requirements in the current environment :
```bash 
pip install -r requirements.txt
```

## 3. Running the Application.

Make sure your schema is up to date by running the following commands :
```bash 
python manage.py makemigrations
python manage.py migrate
```

Then run the following commands to load the initial data and initialize groups :

```bash
python manage.py load_data
python manage.py init_groups
```

To run the server, run the following command :
```bash
python manage.py runserver
```

To generate the UML diagram whithout auto-generated tables like LogEntry, run the following command :
```bash
python manage.py graph_models -a -o my_project.png --exclude-models LogEntry,Session,ContentType,AbstractBaseSession,AbstractBaseUser,PermissionsMixin
```

If you wish to perfom tests simply run : 
```bash
python manage.py test annot.tests.LoadDataTestCase
```


