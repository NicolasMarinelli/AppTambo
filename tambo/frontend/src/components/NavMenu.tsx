import { useEffect, useRef, useState } from "react";
import { NavLink } from "react-router-dom";

import type { User } from "../api/types";

interface NavMenuProps {
  user: User;
  onLogout: () => void;
}

export function NavMenu({ user, onLogout }: NavMenuProps) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;

    function handleClickOutside(event: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    }

    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [open]);

  function close() {
    setOpen(false);
  }

  return (
    <div className="nav-menu" ref={containerRef}>
      <button
        type="button"
        className="hamburger-btn"
        aria-label="Abrir menú"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        <span />
        <span />
        <span />
      </button>

      {open && (
        <div className="nav-drawer">
          <div className="nav-drawer-user">
            {user.username} <span className="nav-drawer-role">({user.role})</span>
          </div>
          <NavLink to="/" end onClick={close}>
            Listado
          </NavLink>
          {(user.role === "admin" || user.role === "operario") && (
            <NavLink to="/nuevo" onClick={close}>
              Cargar ternero
            </NavLink>
          )}
          {(user.role === "admin" || user.role === "operario") && (
            <NavLink to="/suero" onClick={close}>
              Análisis de suero
            </NavLink>
          )}
          {(user.role === "admin" || user.role === "operario") && (
            <NavLink to="/muertes" onClick={close}>
              Carga de muertes
            </NavLink>
          )}
          {(user.role === "admin" || user.role === "operario") && (
            <NavLink to="/guarderia" onClick={close}>
              Largada de guardería
            </NavLink>
          )}
          {user.role === "admin" && (
            <NavLink to="/admin/usuarios" onClick={close}>
              Usuarios
            </NavLink>
          )}
          <button
            className="nav-drawer-logout"
            onClick={() => {
              close();
              onLogout();
            }}
          >
            Salir
          </button>
        </div>
      )}
    </div>
  );
}
