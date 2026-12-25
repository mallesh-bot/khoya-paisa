import pytest

from app.core.names import compare_names

CASES = [
    ("Shri K Venkat Rao", "K. VENKAT RAO", "MATCH"), ("Late Smt. Savitri Bai W/O Ram Lal", "Savitri Bai", "MATCH"), ("Mohd Rafiq", "Mohammed Rafiq", "MATCH"),
    ("K. Venkat Rao", "Kondapalli Venkata Rao", "MINOR"), ("K. Venkat Rao", "Venkata Rao K", "MINOR"), ("VenkataRao Kondapalli", "Venkata Rao Kondapalli", "MINOR"),
    ("Lakshmi Devi", "Laxmi Devi", "MINOR"), ("Subramanian S", "S Subramaniam", "MINOR"), ("K V Rao", "Kondapalli Venkata Rao", "MINOR"),
    ("Krishnamoorthy R", "R Krishnamurthy", "MINOR"), ("Meena Joshi", "Mina Joshi", "MINOR"), ("Anil Kumar Gupta", "Anil K Gupta", "MINOR"), ("Venkata Rao", "K Venkata Rao", "MINOR"),
    ("Venkata Rao", "Kondapalli Venkata Rao", "UNSURE"), ("K V", "Kondapalli Venkata", "UNSURE"), ("Chaudhary Vikram", "Choudhury Vikram", "UNSURE"), ("Sunita Sharma", "Sunil Sharma", "UNSURE"), ("", "Ram Lal", "UNSURE"),
    ("K. Venkat Rao", "K. Venkat Reddy", "MAJOR"), ("Lakshmi Devi", "Lakshmi Kondapalli", "MAJOR"), ("Ramesh Kumar", "Suresh Kumar", "MAJOR"), ("Priya Nair", "Priya Menon", "MAJOR"), ("Anil Shah", "Sunil Shah", "MAJOR|UNSURE"), ("Kiran Patel", "Karan Patel", "MAJOR|UNSURE"), ("Harish Rao", "Girish Rao", "MAJOR|UNSURE"), ("Mohan Lal", "Sohan Lal", "MAJOR|UNSURE"),
    ("Ramesh Kumar", "Anita Sharma", "DIFFERENT"), ("Abdul Khan", "Peter D'Souza", "DIFFERENT"),
    ("Vijay Kumar", "Vijaya Kumar", "MINOR"), ("Ram Das", "Rama Das", "MINOR"), ("Sita Devi", "Seetha Devi", "MINOR"), ("Kamal Nath", "Kamala Nath", "MINOR"),
]


@pytest.mark.parametrize("left,right,expected", CASES)
def test_name_class_is_the_same_both_ways(left, right, expected):
    assert compare_names(left, right)[0] in expected.split("|")
    assert compare_names(right, left)[0] in expected.split("|")


def test_non_latin_text_is_never_guessed():
    assert compare_names("వెంకట్ రావు", "Venkat Rao")[0] == "UNSURE"
