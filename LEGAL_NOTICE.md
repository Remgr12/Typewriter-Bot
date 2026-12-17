# Legal Notice and Privacy Notes

## Independent Project

Typewriter Bot is an independent open-source program released under the [MIT License](LICENSE). It has no connection to Typewriter (`typewriter.at`, `edu.typewriter.at`), the University College of Teacher Education Vorarlberg (*Pädagogische Hochschule Vorarlberg*), or the Austrian Federal Ministry of Education (*BMBWF* / *Marktplatz Lernapps*). Product names and domain names belong to their respective owners.

## Platform Rules and Responsibility

This project was written as a personal browser-automation and desktop UI exercise. Running automated input on a school typing site can break class rules, grading policies, or the site's terms of use. Check the rules that apply to your school and your account before using it. You are responsible for how you use your account.

The program opens a normal visible browser window and leaves sign-in forms, school portal logins, and any browser security checks to the person at the keyboard. As stated in the [MIT License](LICENSE), the software comes `"AS IS"`, without warranties, and the authors are not liable for account restrictions, school penalties, or other damages tied to its use.

## Local Files and Privacy (EU / GDPR Summary)

Typewriter Bot runs on your computer and sends no analytics, crash logs, or account details to the authors or any third-party analytics service. Network traffic goes between your local browser and the site URL you open, along with Selenium Manager's official browser driver download if your browser needs a matching WebDriver binary.

Settings such as theme, speed, mistake rate, lesson mode, and an optional username are stored locally in `~/.typewriter-bot/settings.json`. Passwords typed into the optional login field stay in memory while the window is open and are never saved to `settings.json` or log files.

When *Keep session* is checked, your browser stores its profile and login cookies inside `~/.typewriter-bot/profiles/<browser>/`. You can uncheck that option and delete the `~/.typewriter-bot` directory whenever you want to remove all saved local data.

This is a template for informational purposes. Consult with a qualified attorney for legal advice specific to your situation.
