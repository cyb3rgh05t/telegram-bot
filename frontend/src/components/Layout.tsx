import { Outlet } from "react-router-dom";
import Sidebar from "./layout/Sidebar";
import TopNavbar from "./layout/TopNavbar";

export default function Layout() {
  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <div className="flex-1 flex flex-col min-w-0">
        <TopNavbar />
        <main className="flex-1 overflow-x-hidden overflow-y-auto">
          <div className="adm-content">
            <div className="px-3 sm:px-5 py-4 sm:py-6 space-y-4 sm:space-y-6">
              <Outlet />
            </div>
          </div>
        </main>
      </div>
    </div>
  );
}
