import { useNavigate, useLocation } from "react-router-dom";
import {
  FiHome,
  FiGrid,
  FiUsers,
  FiCreditCard,
  FiSettings,
  FiUsers as FiCommunity,
  FiUser,
  FiLogOut,
  FiBox,
  FiFileText,
  FiShield,
  FiActivity
} from "react-icons/fi";
import { useState, useEffect } from "react";
import { getSessionToken, clearSessionToken } from "../services/session";
import "../styles/sidebar.css";

export default function Sidebar() {
  const navigate = useNavigate();
  const location = useLocation();
  const [credits, setCredits] = useState(120);
  const [userName, setUserName] = useState("User");
  const [userEmail, setUserEmail] = useState("user@mail.com");

  useEffect(() => {
    loadUserInfo();
  }, []);

  const loadUserInfo = async () => {
    const token = getSessionToken();
    if (!token) return;

    try {
      const response = await fetch("http://localhost:8000/users/me", {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      if (response.ok) {
        const data = await response.json();
        setUserName(data.name || data.email?.split("@")[0] || "User");
        setUserEmail(data.email || "user@mail.com");
      }
    } catch (err) {
      console.error("Failed to load user info:", err);
    }
  };

  const handleLogout = () => {
    clearSessionToken();
    navigate("/login");
  };

  const menu = [
    { name: "Home", path: "/dashboard", icon: <FiHome /> },
    { name: "Employees", path: "/employees", icon: <FiUsers /> },
    { name: "Knowledge", path: "/knowledge", icon: <FiFileText /> },
    { name: "Tools", path: "/tools", icon: <FiBox /> },
    { name: "Approvals", path: "/approvals", icon: <FiShield /> },
    { name: "Activity", path: "/logs", icon: <FiActivity /> },
    { name: "Billing", path: "/billing", icon: <FiCreditCard /> },
    { name: "Settings", path: "/settings", icon: <FiSettings /> }
  ];

  return (
    <div className="sidebar">
      {/* LOGO */}
      <div className="sidebar-logo" onClick={() => navigate("/dashboard")}>
        <img src="/logo.png" alt="ONS AI" className="logo-image" />
      </div>

      {/* MENU */}
      <div className="sidebar-menu">
        {menu.map((item) => (
          <div
            key={item.name}
            className={`sidebar-item ${
              location.pathname === item.path || 
              (item.path === "/dashboard" && location.pathname === "/") ||
              location.pathname.startsWith(item.path + "/")
                ? "active"
                : ""
            }`}
            onClick={() => navigate(item.path)}
          >
            <span className="icon">{item.icon}</span>
            <span className="item-text">{item.name}</span>
          </div>
        ))}
      </div>

      {/* CREDITS */}
      <div className="sidebar-credits">
        <p className="credits-label">Credits Left</p>
        <strong className="credits-value">{credits}</strong>
        <div className="credits-bar">
          <div className="credits-fill" style={{ width: `${(credits / 500) * 100}%` }}></div>
        </div>
      </div>

      {/* USER PROFILE */}
      <div className="sidebar-profile">
        <div className="profile-info" onClick={() => navigate("/settings")}>
          <FiUser className="profile-icon" />
          <div className="profile-details">
            <p className="profile-name">{userName}</p>
            <p className="profile-email">{userEmail}</p>
          </div>
        </div>
        <button className="logout-btn" onClick={handleLogout} title="Logout">
          <FiLogOut />
        </button>
      </div>
    </div>
  );
}
