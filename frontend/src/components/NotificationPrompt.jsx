import { useState, useEffect } from "react";
import { NotificationService } from "../services/notifications";

export default function NotificationPrompt() {
  const [showPrompt, setShowPrompt] = useState(false);
  const [dismissed, setDismissed] = useState(false);

  useEffect(() => {
    // Check if we should show the prompt
    const checkNotificationStatus = () => {
      const hasDismissed = localStorage.getItem('notification_prompt_dismissed');
      
      if (hasDismissed) {
        setDismissed(true);
        return;
      }

      if (!NotificationService.isSupported()) {
        return;
      }

      const permission = NotificationService.getPermission();
      
      // Show prompt only if not yet decided
      if (permission === 'default') {
        setShowPrompt(true);
      }
    };

    checkNotificationStatus();
  }, []);

  const handleAllow = async () => {
    const permission = await NotificationService.requestPermission();
    
    if (permission === 'granted') {
      setShowPrompt(false);
      // Show a test notification
      NotificationService.send(
        'Notifications Enabled! 🎉',
        {
          body: "You'll receive notifications when AI employees send you messages.",
        }
      );
    }
  };

  const handleDismiss = () => {
    setShowPrompt(false);
    setDismissed(true);
    localStorage.setItem('notification_prompt_dismissed', 'true');
  };

  if (!showPrompt || dismissed) {
    return null;
  }

  return (
    <div className="notification-prompt-overlay">
      <div className="notification-prompt">
        <div className="notification-prompt-icon">🔔</div>
        
        <h3>Enable Notifications</h3>
        
        <p>
          Get notified when your AI employees send you messages or complete tasks.
          Stay updated in real-time!
        </p>

        <div className="notification-prompt-actions">
          <button 
            className="button buttonGradient" 
            onClick={handleAllow}
          >
            Enable Notifications
          </button>
          
          <button 
            className="button buttonSecondary" 
            onClick={handleDismiss}
          >
            Maybe Later
          </button>
        </div>

        <p className="notification-prompt-note">
          You can change this in your browser settings anytime.
        </p>
      </div>
    </div>
  );
}
