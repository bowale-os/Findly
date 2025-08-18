import { supabase } from '../lib/supabase';

// A simple, line-art Google icon component to avoid external image URLs
// You can replace this with your actual GoogleIcon component if it exists.
const GoogleIcon = () => (
  <svg
    className="w-5 h-5"
    viewBox="0 0 48 48"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
  >
    <path
      d="M43.611 20.083H42V20H24v8h11.303c-1.649 4.657-6.08 8-11.303 8-6.627 0-12-5.373-12-12s5.373-12 12-12c3.059 0 5.842 1.154 7.961 3.039L38.398 9.602C34.557 6.184 29.658 4 24 4 12.955 4 4 12.955 4 24s8.955 20 20 20 20-8.955 20-20c0-1.341-.138-2.65-.389-3.917z"
      fill="#FFC107"
    />
    <path
      d="M6.306 14.691l6.571 4.819C14.655 15.108 18.961 12 24 12c3.059 0 5.842 1.154 7.961 3.039l5.657-5.657C34.557 6.184 29.658 4 24 4 16.318 4 9.656 8.337 6.306 14.691z"
      fill="#FF3D00"
    />
    <path
      d="M24 44c5.166 0 9.86-1.977 13.409-5.192l-6.19-5.238C29.211 35.091 26.715 36 24 36c-5.222 0-9.519-3.483-11.127-8.169l-6.571 4.819C9.656 39.663 16.318 44 24 44z"
      fill="#4CAF50"
    />
    <path
      d="M43.611 20.083H42V20H24v8h11.303c-.792 2.237-2.231 4.166-4.087 5.571l6.19 5.238C42.012 36.49 44 30.861 44 24c0-1.341-.138-2.65-.389-3.917z"
      fill="#1976D2"
    />
  </svg>
);

export function SignInWithGoogle() {
  const handleSignIn = async () => {
    const { error } = await supabase.auth.signInWithOAuth({
      provider: 'google',
      options: {
        redirectTo: `${window.location.origin}/dashboard`, 
      },
    });

    if (error) {
      console.error('Error signing in with Google:', error);
    }
  };

  return (
    <button
      onClick={handleSignIn}
      className="
        group relative w-full px-6 py-4 bg-white border-2 border-gray-200 
        rounded-xl text-gray-700 font-semibold text-base
        hover:border-gray-300 hover:shadow-lg hover:shadow-gray-100
        active:scale-[0.98] active:shadow-md
        transition-all duration-200 ease-out
        focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2
        focus:border-blue-500
      "
    >
      <div className="flex items-center justify-center space-x-3">
        <div className="
          w-6 h-6 bg-white rounded-lg shadow-sm border border-gray-100
          flex items-center justify-center
          group-hover:shadow-md transition-shadow duration-200
        ">
          <GoogleIcon />
        </div>
        <span className="text-gray-800 font-medium">Continue with Google</span>
      </div>
      
      {/* Subtle hover effect */}
      <div className="
        absolute inset-0 bg-gradient-to-r from-blue-50/0 via-blue-50/30 to-blue-50/0
        opacity-0 group-hover:opacity-100 transition-opacity duration-300
        rounded-xl pointer-events-none
      "></div>
    </button>
  );
}
