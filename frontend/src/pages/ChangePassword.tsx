import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';
import { KeyRound, LogOut } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { useAuthContext } from '@/contexts/AuthContext';

/** Must match the check in backend/routers/login.py. */
const MIN_LENGTH = 10;

const ChangePassword = () => {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { user, changePassword, logout } = useAuthContext();

  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [confirm, setConfirm] = useState('');
  const [error, setError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (next.length < MIN_LENGTH) return setError(t('settings:changePassword.tooShort'));
    if (next !== confirm) return setError(t('settings:changePassword.mismatch'));
    if (next === current) return setError(t('settings:changePassword.unchanged'));

    setError('');
    setIsSubmitting(true);
    try {
      await changePassword(current, next);
      navigate('/dashboard', { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : t('settings:changePassword.failed'));
      setIsSubmitting(false);
    }
  };

  const fields = [
    { id: 'current-password', label: 'current', value: current, onChange: setCurrent, autoComplete: 'current-password' },
    { id: 'new-password', label: 'new', value: next, onChange: setNext, autoComplete: 'new-password' },
    { id: 'confirm-password', label: 'confirm', value: confirm, onChange: setConfirm, autoComplete: 'new-password' },
  ];

  return (
    <main className="min-h-screen bg-background flex items-center justify-center py-12 px-4">
      <form onSubmit={handleSubmit} className="neu-card bg-card rounded-3xl p-6 sm:p-8 w-full max-w-[440px] space-y-5">
        <div>
          <h1 className="text-xl font-bold text-foreground">{t('settings:changePassword.title')}</h1>
          <p className="text-sm text-muted-foreground mt-1">
            {t(user?.mustChangePassword ? 'settings:changePassword.required' : 'settings:changePassword.subtitle')}
          </p>
        </div>

        {error && (
          <div role="alert" className="bg-red-500/10 border border-red-500/20 rounded-xl px-4 py-3 text-sm text-red-600 dark:text-red-400">
            {error}
          </div>
        )}

        {/* Lets password managers attach the new password to the right account */}
        <input type="email" autoComplete="username" value={user?.email ?? ''} readOnly hidden />

        {fields.map(({ id, label, value, onChange, autoComplete }) => (
          <div key={id} className="space-y-2">
            <Label htmlFor={id}>{t(`settings:changePassword.${label}`)}</Label>
            <Input
              id={id}
              type="password"
              required
              autoComplete={autoComplete}
              value={value}
              onChange={(e) => onChange(e.target.value)}
              disabled={isSubmitting}
              className="neu-basin"
            />
          </div>
        ))}

        <Button type="submit" className="w-full gap-2" disabled={isSubmitting}>
          <KeyRound className="w-4 h-4" />
          {t(isSubmitting ? 'settings:changePassword.saving' : 'settings:changePassword.submit')}
        </Button>
        {/* ProtectedRoute redirects to /login once the session is gone */}
        <Button type="button" variant="ghost" className="w-full gap-2" onClick={() => void logout()} disabled={isSubmitting}>
          <LogOut className="w-4 h-4" />
          {t('common:auth.signOut')}
        </Button>
      </form>
    </main>
  );
};

export default ChangePassword;
