import React, { useEffect, useState } from 'react';
import { ExternalLink, Loader2, Save, User } from 'lucide-react';
import { api } from '../api/client';
import { useToast } from '../context/ToastContext';

export default function ProfileSettings() {
  const { addToast } = useToast();
  const [form, setForm] = useState(null);
  const [skillsText, setSkillsText] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    (async () => {
      try {
        const data = await api.getProfile();
        setForm(data);
        setSkillsText((data.skills || []).join(', '));
      } catch (err) {
        addToast(err.message, 'error');
      }
    })();
  }, [addToast]);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload = {
        ...form,
        skills: skillsText
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
        graduation_year: form.graduation_year ? Number(form.graduation_year) : null,
        follow_up_after_days: Number(form.follow_up_after_days) || 7,
      };
      const updated = await api.updateProfile(payload);
      setForm(updated);
      addToast('Profile and signature settings saved.', 'success');
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setSaving(false);
    }
  };

  if (!form) {
    return <div className="p-10 text-center text-sm text-slate-400">Loading profile...</div>;
  }

  return (
    <form onSubmit={handleSave} className="space-y-6 max-w-4xl">
      <div className="card p-6 space-y-5">
        <h2 className="text-base font-semibold text-slate-900 dark:text-white flex items-center gap-2">
          <User className="w-5 h-5 text-brand-500" />
          Personal & Academic Profile
        </h2>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="label">Full Name</label>
            <input
              className="input"
              value={form.name || ''}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              required
            />
          </div>
          <div>
            <label className="label">Email</label>
            <input
              className="input"
              value={form.email || ''}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              required
            />
          </div>
          <div className="sm:col-span-2">
            <label className="label">Education Summary</label>
            <input
              className="input"
              value={form.education || ''}
              onChange={(e) => setForm({ ...form, education: e.target.value })}
            />
          </div>
          <div>
            <label className="label">Signature Headline</label>
            <input
              className="input"
              value={form.headline || ''}
              onChange={(e) => setForm({ ...form, headline: e.target.value })}
              placeholder="MCA Candidate | BCA Graduate"
            />
          </div>
          <div>
            <label className="label">Expected Graduation Year</label>
            <input
              type="number"
              className="input"
              value={form.graduation_year || ''}
              onChange={(e) => setForm({ ...form, graduation_year: e.target.value })}
            />
          </div>
          <div>
            <label className="label">Phone (optional)</label>
            <input
              className="input"
              value={form.phone || ''}
              onChange={(e) => setForm({ ...form, phone: e.target.value })}
            />
          </div>
          <div>
            <label className="label">Location</label>
            <input
              className="input"
              value={form.location || ''}
              onChange={(e) => setForm({ ...form, location: e.target.value })}
            />
          </div>
        </div>
      </div>

      {/* Professional Links */}
      <div className="card p-6 space-y-4">
        <div>
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
            Professional Profile Links (auto-added & clickable in every HTML email)
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
            All three links are automatically appended and rendered as clickable hyperlinks in your generated emails.
          </p>
        </div>

        <div className="space-y-3">
          {[
            { key: 'linkedin_url', label: 'LinkedIn URL' },
            { key: 'github_url', label: 'GitHub URL' },
            { key: 'leetcode_url', label: 'LeetCode URL' },
          ].map(({ key, label }) => (
            <div key={key}>
              <label className="label">{label}</label>
              <div className="flex gap-2">
                <input
                  type="url"
                  className="input"
                  value={form[key] || ''}
                  onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                />
                {form[key] && (
                  <a
                    href={form[key]}
                    target="_blank"
                    rel="noreferrer"
                    className="btn-secondary px-3 shrink-0"
                    title={`Open ${label}`}
                  >
                    <ExternalLink className="w-4 h-4" />
                  </a>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Skills & Signature */}
      <div className="card p-6 space-y-4">
        <div>
          <label className="label">Candidate Skill Reference List (comma-separated)</label>
          <textarea
            rows={3}
            className="input"
            value={skillsText}
            onChange={(e) => setSkillsText(e.target.value)}
          />
          <p className="text-[11px] text-slate-400 mt-1">
            Skills are only highlighted in an email when actually supported by the selected resume PDF.
          </p>
        </div>

        <div>
          <label className="label">Editable Email Signature Template</label>
          <textarea
            rows={6}
            className="input font-mono text-xs leading-relaxed"
            value={form.signature_template || ''}
            onChange={(e) => setForm({ ...form, signature_template: e.target.value })}
          />
        </div>

        <div className="max-w-xs">
          <label className="label">Suggest Follow-up After (days)</label>
          <input
            type="number"
            min={1}
            max={60}
            className="input"
            value={form.follow_up_after_days || 7}
            onChange={(e) => setForm({ ...form, follow_up_after_days: e.target.value })}
          />
        </div>

        <div className="flex justify-end pt-2">
          <button type="submit" disabled={saving} className="btn-primary">
            {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
            Save Profile Settings
          </button>
        </div>
      </div>
    </form>
  );
}
