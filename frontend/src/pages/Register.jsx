import AuthForm from '../components/AuthForm'
import { useAuth } from '../context/AuthContext'

export default function Register() {
  const { register } = useAuth()
  return (
    <AuthForm
      title="Create an account"
      intro="Your name is shown on the predictions leaderboard. Your email isn't shown to anyone."
      fields={[
        { name: 'name', label: 'Name', autoComplete: 'nickname' },
        { name: 'email', label: 'Email', type: 'email', autoComplete: 'email' },
        {
          name: 'password',
          label: 'Password',
          type: 'password',
          autoComplete: 'new-password',
          minLength: 8,
          hint: 'At least 8 characters.',
        },
      ]}
      submitLabel="Create account"
      onSubmit={({ name, email, password }) => register(name, email, password)}
      footer={{ text: 'Already have an account?', link: 'Sign in', to: '/login' }}
    />
  )
}
