frappe.ui.form.on('Orbit Chat Video', {
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.video_url) {
			frm.add_custom_button(__('Fetch transcript from YouTube'), () => {
				frappe.call({
					method: 'orbit_desk.chat.fetch_video_transcript',
					args: { docname: frm.doc.name },
					freeze: true,
					callback: () => frm.reload_doc(),
				});
			});
		}
		frm.add_custom_button(__('Load attached captions'), () => {
			frappe.call({
				method: 'orbit_desk.chat.load_caption_file',
				args: { docname: frm.doc.name },
				freeze: true,
				callback: () => frm.reload_doc(),
			});
		});
	},
});
