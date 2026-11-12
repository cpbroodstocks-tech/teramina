import { lazy } from "react";

import { Navigate } from "react-router-dom";
import PrivateRoute from "routes/private";

const Research = lazy(() => import("features/research"));

const SignIn = lazy(() => import("pages/signin"));
const SignUp = lazy(() => import("pages/signup"));
const NotFound = lazy(() => import("pages/notfound"));

export const routes = [
  { path: "/", element: <Navigate to="/dashboard/research" replace />, exact: true },
  { path: "/dashboard", element: <Navigate to="/dashboard/research" replace />, exact: true },
  {
    path: "/dashboard/research",
    element: (
      <PrivateRoute>
        <Research />
      </PrivateRoute>
    ),
    exact: true,
  },
  { path: "/signin", element: <SignIn />, exact: true },
  { path: "/signup", element: <SignUp />, exact: true },
  { path: "*", element: <NotFound />, exact: false },
];

export default routes;
