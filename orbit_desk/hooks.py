app_name = "orbit_desk"
app_title = "Orbit Desk"
app_publisher = "Mahmoud Sultan"
app_description = "Modern animated desk theme with one-click theme and AR/EN switch"
app_email = "mahmoudosama651@gmail.com"
app_license = "gpl-3.0"

# Every asset URL carries ASSET_VERSION as a query string. A rebuild or an update then asks the
# browser for a URL it has never cached, so nobody is left on a stale file. Without it a desk can
# run new JS against an old stylesheet (a split cache) and the top bar shows as unstyled text.
# BUMP THIS whenever anything under orbit_desk/public/ changes, together with the README line.
ASSET_VERSION = "2026.12.29"
_V = "?v=" + ASSET_VERSION

# Plain files, no bundler step, so the same app loads on v15 and v16.
app_include_css = ["/assets/orbit_desk/css/orbit_tokens.css" + _V, "/assets/orbit_desk/css/orbit_desk.css" + _V]
app_include_js = ["/assets/orbit_desk/js/icons.js" + _V, "/assets/orbit_desk/js/studio.js" + _V, "/assets/orbit_desk/js/orbit_desk.js" + _V, "/assets/orbit_desk/js/topbar.js" + _V, "/assets/orbit_desk/js/chat.js" + _V, "/assets/orbit_desk/js/palette.js" + _V, "/assets/orbit_desk/js/today.js" + _V, "/assets/orbit_desk/js/chatter.js" + _V, "/assets/orbit_desk/js/odform.js" + _V]
web_include_css = ["/assets/orbit_desk/css/orbit_tokens.css" + _V, "/assets/orbit_desk/css/login.css" + _V]
web_include_js = ["/assets/orbit_desk/js/login.js" + _V]

boot_session = "orbit_desk.api.extend_boot"

# Orbit Mate: pre-build each desk user's morning ToDo summary (06:00 server time).
scheduler_events = {
	"cron": {
		"0 6 * * *": ["orbit_desk.work.daily_briefs"]
	}
}
