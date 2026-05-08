import ProfileMenu from "./ProfileMenu";

export default function Topbar() {
  return (
    <div className="topbar">
      <input
        className="search"
        placeholder="Search employees, tasks..."
      />

      <div className="topbar-actions">
        <button className="theme-btn">
          Theme
        </button>
        <ProfileMenu />
      </div>
    </div>
  );
}
