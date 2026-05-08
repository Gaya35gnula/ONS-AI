/**
 * Browser Notifications Service
 * Handles notification permissions and sending notifications
 */

export const NotificationService = {
  /**
   * Check if notifications are supported
   */
  isSupported() {
    return 'Notification' in window;
  },

  /**
   * Get current notification permission status
   */
  getPermission() {
    if (!this.isSupported()) return 'denied';
    return Notification.permission;
  },

  /**
   * Request notification permission from user
   */
  async requestPermission() {
    if (!this.isSupported()) {
      console.warn('Notifications are not supported in this browser');
      return 'denied';
    }

    if (Notification.permission === 'granted') {
      return 'granted';
    }

    try {
      const permission = await Notification.requestPermission();
      return permission;
    } catch (error) {
      console.error('Error requesting notification permission:', error);
      return 'denied';
    }
  },

  /**
   * Send a notification
   * @param {string} title - Notification title
   * @param {object} options - Notification options (body, icon, tag, etc.)
   */
  async send(title, options = {}) {
    if (!this.isSupported()) {
      console.warn('Notifications not supported');
      return null;
    }

    if (Notification.permission !== 'granted') {
      console.warn('Notification permission not granted');
      return null;
    }

    try {
      const notification = new Notification(title, {
        icon: '/favicon.ico',
        badge: '/favicon.ico',
        ...options
      });

      // Auto-close after 5 seconds
      setTimeout(() => notification.close(), 5000);

      return notification;
    } catch (error) {
      console.error('Error sending notification:', error);
      return null;
    }
  },

  /**
   * Send notification for AI employee message
   * @param {string} employeeName - Name of the employee
   * @param {string} message - Message content preview
   * @param {string} employeeId - Employee ID for navigation
   */
  async notifyNewMessage(employeeName, message, employeeId) {
    const preview = message.length > 100 ? message.substring(0, 100) + '...' : message;
    
    const notification = await this.send(
      `${employeeName} sent a message`,
      {
        body: preview,
        tag: `employee-${employeeId}`,
        data: { employeeId },
        requireInteraction: false
      }
    );

    // Handle notification click to navigate to chat
    if (notification) {
      notification.onclick = () => {
        window.focus();
        window.location.href = `/chat/${employeeId}`;
        notification.close();
      };
    }

    return notification;
  }
};

/**
 * Get unread message count for all employees
 */
export const getUnreadCounts = () => {
  try {
    const counts = localStorage.getItem('unread_messages');
    return counts ? JSON.parse(counts) : {};
  } catch (error) {
    console.error('Error reading unread counts:', error);
    return {};
  }
};

/**
 * Set unread count for a specific employee
 */
export const setUnreadCount = (employeeId, count) => {
  try {
    const counts = getUnreadCounts();
    counts[employeeId] = count;
    localStorage.setItem('unread_messages', JSON.stringify(counts));
  } catch (error) {
    console.error('Error setting unread count:', error);
  }
};

/**
 * Increment unread count for a specific employee
 */
export const incrementUnreadCount = (employeeId) => {
  const counts = getUnreadCounts();
  const current = counts[employeeId] || 0;
  setUnreadCount(employeeId, current + 1);
};

/**
 * Clear unread count for a specific employee
 */
export const clearUnreadCount = (employeeId) => {
  setUnreadCount(employeeId, 0);
};

/**
 * Get total unread count across all employees
 */
export const getTotalUnreadCount = () => {
  const counts = getUnreadCounts();
  return Object.values(counts).reduce((sum, count) => sum + count, 0);
};
