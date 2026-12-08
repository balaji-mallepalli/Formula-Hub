import AuthForm from '../components/AuthForm'
import { useAuth } from '../context/AuthContext'

export default function Login() {
  const { login } = useAuth()
  return (
    <AuthForm
      title="Sign in"
      intro="To play the predictions game, keep your Ask AI chats and follow your favourite driver."
      fields={[
        { name: 'email', label: 'Email', type: 'email', autoComplete: 'email' },
        { name: 'password', label: 'Password', type: 'password', autoComplete: 'current-password' },
      ]}
      submitLabel="Sign in"
      onSubmit={({ email, password }) => login(email, password)}
      footer={{ text: 'New here?', link: 'Create an account', to: '/register' }}
    />
  )
}
