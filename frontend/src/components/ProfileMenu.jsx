import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { clearSessionToken } from "../services/session";

export default function ProfileMenu() {
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();

  function logout() {
    clearSessionToken();
    localStorage.removeItem("token");
    navigate("/");
  }

  return (
    <div className="profile-menu">
      <div
        className="avatar"
        onClick={() => setOpen(!open)}
      >
        JD
      </div>

      {open && (
        <div className="dropdown">
          <Link to="/profile">Profile</Link>
          <Link to="/account">Account</Link>

          <button type="button">
            Toggle Theme
          </button>

          <button
            type="button"
            className="logout-btn"
            onClick={logout}
          >
            Sign Out
          </button>
        </div>
      )}
    </div>
  );
}
