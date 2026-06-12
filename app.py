from flask import Flask, render_template, request, redirect, session
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
import os

app = Flask(__name__)
app.secret_key = "tajny_klucz"


class UnemploymentAnalyzer:
    def __init__(self, file_path):
        self.file_path = file_path
        self.df = None
        self.years = [str(year) for year in range(2015, 2026)]

    def load_data(self):
        self.df = pd.read_csv(self.file_path, sep=";", encoding="utf-8")

        self.df = self.df.drop(columns=["Kod"], errors="ignore")
        self.df = self.df.dropna(axis=1, how="all")

        new_columns = ["Nazwa"]
        for col in self.df.columns[1:]:
            year = col.split(";")[1]
            new_columns.append(year)

        self.df.columns = new_columns

        for year in self.years:
            self.df[year] = self.df[year].astype(str).str.replace(",", ".").astype(float)

        return self.df

    def get_poland_trend(self):
        poland = self.df[self.df["Nazwa"] == "POLSKA"]
        return [float(poland[year].iloc[0]) for year in self.years]

    def get_ranking_2025(self):
        ranking = self.df[self.df["Nazwa"] != "POLSKA"][["Nazwa", "2025"]]
        ranking = ranking.sort_values(by="2025")
        return ranking

    def get_average_by_region(self):
        regions = self.df[self.df["Nazwa"] != "POLSKA"].copy()
        regions["Średnia"] = regions[self.years].mean(axis=1)
        return regions[["Nazwa", "Średnia"]].sort_values(by="Średnia")

    def get_summary(self):
        ranking = self.get_ranking_2025()
        lowest = ranking.iloc[0]
        highest = ranking.iloc[-1]

        poland_values = self.get_poland_trend()
        start_value = poland_values[0]
        end_value = poland_values[-1]
        change = round(end_value - start_value, 1)

        return {
            "lowest_region": lowest["Nazwa"],
            "lowest_value": lowest["2025"],
            "highest_region": highest["Nazwa"],
            "highest_value": highest["2025"],
            "start_value": start_value,
            "end_value": end_value,
            "change": change
        }

    def create_charts(self):
        os.makedirs("static/charts", exist_ok=True)

        # Wykres 1 - trend bezrobocia w Polsce
        plt.figure(figsize=(10, 5))
        plt.plot(self.years, self.get_poland_trend(), marker="o")
        plt.title("Stopa bezrobocia w Polsce w latach 2015-2025")
        plt.xlabel("Rok")
        plt.ylabel("Stopa bezrobocia [%]")
        plt.grid(True)
        plt.tight_layout()
        plt.savefig("static/charts/polska_trend.png")
        plt.close()

        # Wykres 2 - ranking województw w 2025
        ranking = self.get_ranking_2025()
        plt.figure(figsize=(11, 6))
        plt.bar(ranking["Nazwa"], ranking["2025"])
        plt.title("Stopa bezrobocia w województwach w 2025 roku")
        plt.xlabel("Województwo")
        plt.ylabel("Stopa bezrobocia [%]")
        plt.xticks(rotation=75, ha="right")
        plt.tight_layout()
        plt.savefig("static/charts/ranking_2025.png")
        plt.close()

        # Wykres 3 - średnie bezrobocie
        average = self.get_average_by_region()
        plt.figure(figsize=(11, 6))
        plt.bar(average["Nazwa"], average["Średnia"])
        plt.title("Średnia stopa bezrobocia w latach 2015-2025")
        plt.xlabel("Województwo")
        plt.ylabel("Średnia stopa bezrobocia [%]")
        plt.xticks(rotation=75, ha="right")
        plt.tight_layout()
        plt.savefig("static/charts/srednia.png")
        plt.close()


def init_db():
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    cursor.execute("""
        INSERT OR IGNORE INTO users (username, password)
        VALUES (?, ?)
    """, ("admin", "admin123"))

    conn.commit()
    conn.close()


@app.route("/")
def home():
    return redirect("/login")


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None

    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = sqlite3.connect("users.db")
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM users WHERE username=? AND password=?",
            (username, password)
        )
        user = cursor.fetchone()
        conn.close()

        if user:
            session["username"] = username
            return redirect("/dashboard")
        else:
            error = "Nieprawidłowy login lub hasło"

    return render_template("login.html", error=error)


@app.route("/dashboard")
def dashboard():
    if "username" not in session:
        return redirect("/login")

    analyzer = UnemploymentAnalyzer("data/bezrobocie.csv")
    df = analyzer.load_data()
    analyzer.create_charts()

    summary = analyzer.get_summary()
    ranking = analyzer.get_ranking_2025().to_dict(orient="records")
    average = analyzer.get_average_by_region().to_dict(orient="records")
    table_data = df.to_dict(orient="records")
    years = analyzer.years

    return render_template(
        "dashboard.html",
        username=session["username"],
        summary=summary,
        ranking=ranking,
        average=average,
        table_data=table_data,
        years=years
    )


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


if __name__ == "__main__":
    init_db()
    app.run(debug=True)