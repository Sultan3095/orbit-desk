app_name = "orbit_desk"
app_title = "Orbit Desk"
app_publisher = "Mahmoud Sultan"
app_description = "Modern animated desk theme with one-click theme and AR/EN switch"
app_email = "mahmoudosama651@gmail.com"
app_license = "gpl-3.0"

# Plain files, no bundler step, so the same app loads on v15 and v16.
app_include_css = ["/assets/orbit_desk/css/orbit_tokens.css", "/assets/orbit_desk/css/orbit_desk.css"]
app_include_js = ["/assets/orbit_desk/js/icons.js", "/assets/orbit_desk/js/studio.js", "/assets/orbit_desk/js/orbit_desk.js", "/assets/orbit_desk/js/topbar.js", "/assets/orbit_desk/js/chat.js", "/assets/orbit_desk/js/palette.js", "/assets/orbit_desk/js/today.js", "/assets/orbit_desk/js/chatter.js", "/assets/orbit_desk/js/odform.js"]
web_include_css = ["/assets/orbit_desk/css/orbit_tokens.css", "/assets/orbit_desk/css/login.css"]
web_include_js = ["/assets/orbit_desk/js/login.js"]

boot_session = "orbit_desk.api.extend_boot"

# Orbit Mate: pre-build each desk user's morning ToDo summary (06:00 server time).
scheduler_events = {
	"cron": {
		"0 6 * * *": ["orbit_desk.work.daily_briefs"]
	}
}
