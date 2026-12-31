import { useTranslation } from 'react-i18next';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { KeyRound, LogOut } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { useAuthContext } from '@/contexts/AuthContext';

type ProfileTabProps = {
  user: { name?: string; email?: string; role?: string } | null;
  onNameChange?: (name: string) => void;
};

export const ProfileTab = ({ user, onNameChange }: ProfileTabProps) => {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { logout } = useAuthContext();

  const handleSignOut = async () => {
    await logout();
    navigate('/login', { replace: true });
  };

  const displayName = user?.name || 'Account';
  const displayEmail = user?.email || '';

  return (
    <Card>
      <CardHeader className="pb-3 sm:pb-6">
        <CardTitle className="text-base sm:text-lg">{t('settings:section.profile')}</CardTitle>
        <CardDescription className="text-xs sm:text-sm">{t('settings:profileDescription')}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-6 sm:space-y-8">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div className="flex items-center gap-4 sm:gap-6">
            <div className="w-12 h-12 sm:w-16 sm:h-16 rounded-2xl bg-primary/10 flex items-center justify-center flex-shrink-0 overflow-hidden">
              <span className="text-xl sm:text-2xl font-bold text-primary">
                {displayName.charAt(0).toUpperCase()}
              </span>
            </div>
            <div className="min-w-0">
              <p className="text-base sm:text-lg font-semibold truncate">{displayName}</p>
              <p className="text-sm text-muted-foreground truncate">{displayEmail}</p>
              <p className="text-xs sm:text-sm text-primary capitalize mt-0.5 sm:mt-1">
                {t('settings:roleAccount', { role: user?.role })}
              </p>
            </div>
          </div>

          <div className="flex flex-col sm:flex-row gap-3 w-full sm:w-auto">
            <Button variant="outline" className="w-full sm:w-auto gap-2" onClick={() => navigate('/change-password')}>
              <KeyRound className="w-4 h-4" />
              {t('settings:changePassword.title')}
            </Button>
            <Button variant="destructive" className="w-full sm:w-auto gap-2" onClick={handleSignOut}>
              <LogOut className="w-4 h-4" />
              {t('common:auth.signOut')}
            </Button>
          </div>
        </div>

        <div className="space-y-4 max-w-md pt-4 border-t border-border/50">
          <div className="space-y-2">
            <Label htmlFor="name">{t('settings:name', 'Name')}</Label>
            <Input
              id="name"
              value={displayName}
              onChange={(e) => onNameChange?.(e.target.value)}
              placeholder="Your name"
              className="neu-basin"
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="email">{t('settings:email', 'Email')}</Label>
            <Input
              id="email"
              value={displayEmail}
              disabled
              className="neu-basin opacity-50 cursor-not-allowed"
            />
          </div>
        </div>
      </CardContent>
    </Card>
  );
};
