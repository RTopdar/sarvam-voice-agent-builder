// Typed Redux hooks, so components get the app's dispatch and state types without repeating them.
import { useDispatch, useSelector } from "react-redux";
import type { AppDispatch, RootState } from "./store";

/** `useDispatch` typed to the app store, so dispatched thunks type-check. */
export const useAppDispatch = useDispatch.withTypes<AppDispatch>();
export const useAppSelector = useSelector.withTypes<RootState>();
